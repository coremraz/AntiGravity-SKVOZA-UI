package main

import (
	"archive/zip"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	_ "embed"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

//go:embed plan.json.gz
var compressed []byte

type edit struct {
	Start, Size int
	Data        []byte
}
type release struct {
	Stock, Shell, UI, PatchedUI, Archive string
	ArchiveSize                          int64
	Offsets                              []int64
	AsarOps, UIOps                       []edit
}

func payload() (*release, error) {
	stream, err := gzip.NewReader(bytes.NewReader(compressed))
	if err != nil {
		return nil, err
	}
	defer stream.Close()
	var p release
	err = json.NewDecoder(stream).Decode(&p)
	return &p, err
}
func hash(data []byte) string { return fmt.Sprintf("%x", sha256.Sum256(data)) }
func fileHash(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	_, err = io.Copy(h, f)
	return fmt.Sprintf("%x", h.Sum(nil)), err
}
func delta(src []byte, ops []edit, want string) ([]byte, error) {
	var dst bytes.Buffer
	for _, op := range ops {
		if op.Data != nil {
			dst.Write(op.Data)
			continue
		}
		if op.Start < 0 || op.Size < 0 || op.Start > len(src)-op.Size {
			return nil, fmt.Errorf("invalid release delta")
		}
		dst.Write(src[op.Start : op.Start+op.Size])
	}
	if hash(dst.Bytes()) != want {
		return nil, fmt.Errorf("patched output checksum mismatch")
	}
	return dst.Bytes(), nil
}
func stockArchive(f *os.File, p *release) (*zip.Reader, error) {
	for _, offset := range p.Offsets {
		r := io.NewSectionReader(f, offset, p.ArchiveSize)
		var magic [4]byte
		if _, err := r.ReadAt(magic[:], 0); err != nil || string(magic[:]) != "PK\x03\x04" {
			continue
		}
		h := sha256.New()
		if _, err := io.Copy(h, r); err != nil {
			return nil, err
		}
		if fmt.Sprintf("%x", h.Sum(nil)) == p.Archive {
			return zip.NewReader(io.NewSectionReader(f, offset, p.ArchiveSize), p.ArchiveSize)
		}
	}
	return nil, fmt.Errorf("unsupported embedded interface; expected stock Antigravity Desktop 2.39.0")
}
func renderTo(z *zip.Reader, out string, p *release) error {
	if err := os.Mkdir(out, 0755); err != nil {
		return err
	}
	for _, entry := range z.File {
		rel := filepath.FromSlash(entry.Name)
		if !filepath.IsLocal(rel) || strings.Contains(entry.Name, "\\") || entry.Mode()&os.ModeSymlink != 0 {
			return fmt.Errorf("invalid archive path")
		}
		path := filepath.Join(out, rel)
		if entry.FileInfo().IsDir() {
			if err := os.MkdirAll(path, 0755); err != nil {
				return err
			}
			continue
		}
		if err := os.MkdirAll(filepath.Dir(path), 0755); err != nil {
			return err
		}
		r, err := entry.Open()
		if err != nil {
			return err
		}
		err = func() error {
			defer r.Close()
			w, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
			if err != nil {
				return err
			}
			if entry.Name == "main.js" {
				var src, patched []byte
				src, err = io.ReadAll(r)
				if err == nil && hash(src) != p.UI {
					err = fmt.Errorf("unknown renderer")
				}
				if err == nil {
					patched, err = delta(src, p.UIOps, p.PatchedUI)
				}
				if err == nil {
					_, err = w.Write(patched)
				}
			} else {
				_, err = io.Copy(w, r)
			}
			closeErr := w.Close()
			if err != nil {
				return err
			}
			return closeErr
		}()
		if err != nil {
			return err
		}
	}
	return nil
}
