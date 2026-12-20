package main

import (
	"archive/zip"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	_ "embed"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

//go:embed plan.json.gz
var compressed []byte

type rendererRule struct {
	Before, After, Label string
	Count                int
}
type rendererProfile struct {
	Marker       string
	Dependencies map[string][]string
	Rules        []rendererRule
}
type release struct {
	Renderers         []rendererProfile
	ShellRules        map[string][]replacement
	ShellDependencies map[string][]string
	Modules           map[string]string
	Prefix, Suffix    string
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

// Locate embedded ZIP archives by their central directory, even if a build moved
// the archive or changed its compression, timestamps, translations or images.
func findInterface(f *os.File) (*zip.Reader, error) {
	buf := make([]byte, 1<<20)
	endMarker := []byte("PK\x05\x06")
	for offset := int64(0); ; {
		n, err := f.ReadAt(buf, offset)
		if err != nil && err != io.EOF {
			return nil, err
		}
		for start := 0; start < n; {
			pos := bytes.Index(buf[start:n], endMarker)
			if pos < 0 {
				break
			}
			end := offset + int64(start+pos)
			start += pos + len(endMarker)
			z := interfaceAt(f, end)
			if z != nil {
				return z, nil
			}
		}
		if err == io.EOF {
			break
		}
		offset += int64(n - len(endMarker) + 1)
	}
	return nil, fmt.Errorf("Antigravity interface archive with index.html and main.js not found in %s", f.Name())
}

func interfaceAt(f *os.File, end int64) *zip.Reader {
	var record [22]byte
	if _, err := f.ReadAt(record[:], end); err != nil {
		return nil
	}
	directorySize := int64(binary.LittleEndian.Uint32(record[12:16]))
	directoryOffset := int64(binary.LittleEndian.Uint32(record[16:20]))
	commentSize := int64(binary.LittleEndian.Uint16(record[20:22]))
	begin := end - directorySize - directoryOffset
	var sig [4]byte
	if begin < 0 {
		return nil
	}
	if _, err := f.ReadAt(sig[:], begin); err != nil || string(sig[:]) != "PK\x03\x04" {
		return nil
	}
	size := end - begin + 22 + commentSize
	z, err := zip.NewReader(io.NewSectionReader(f, begin, size), size)
	if err != nil {
		return nil
	}
	var index, main int
	for _, entry := range z.File {
		switch entry.Name {
		case "index.html":
			index++
		case "main.js":
			main++
		}
	}
	if index != 1 || main != 1 {
		return nil
	}
	return z
}

func checkBindings(src string, label string, dependencies []string) error {
	for _, key := range dependencies {
		if !strings.Contains(src, key) {
			return fmt.Errorf("%s changed: missing %q", label, key)
		}
	}
	return nil
}

// Match every rule against the original code. Apply the non-overlapping edits
// in one pass so unrelated changes are copied exactly, including line endings.
func patchRenderer(src string, p *release) ([]byte, error) {
	if strings.Contains(src, "/* ANTIGRAVITY_FILE_QUICKLOOK_V1 */") || strings.Contains(src, "function agyRememberReference(") {
		return nil, fmt.Errorf("main.js already contains SKVOZA UI changes")
	}
	var selected *rendererProfile
	for i := range p.Renderers {
		profile := &p.Renderers[i]
		if profile.Marker == "" || !strings.Contains(src, profile.Marker) {
			continue
		}
		if selected != nil {
			return nil, fmt.Errorf("main.js: ambiguous renderer layout")
		}
		selected = profile
	}
	if selected == nil || len(selected.Rules) == 0 {
		return nil, fmt.Errorf("main.js: unknown renderer layout. Check for a newer SKVOZA UI release")
	}
	rules := selected.Rules
	labels := make([]string, 0, len(selected.Dependencies))
	for label := range selected.Dependencies {
		labels = append(labels, label)
	}
	sort.Strings(labels)
	for _, label := range labels {
		if err := checkBindings(src, "main.js: "+label, selected.Dependencies[label]); err != nil {
			return nil, err
		}
	}
	type match struct {
		start int
		rule  rendererRule
	}
	matches := make([]match, 0, len(rules))
	for _, rule := range rules {
		if rule.Before == "" || rule.Count < 1 {
			return nil, fmt.Errorf("invalid edit for %s", rule.Label)
		}
		pos := 0
		for i := 0; i < rule.Count; i++ {
			found := strings.Index(src[pos:], rule.Before)
			if found < 0 {
				return nil, fmt.Errorf("main.js: missing code for %s", rule.Label)
			}
			pos += found
			matches = append(matches, match{pos, rule})
			pos += len(rule.Before)
		}
		if strings.Contains(src[pos:], rule.Before) {
			return nil, fmt.Errorf("main.js: ambiguous code for %s", rule.Label)
		}
	}
	sort.Slice(matches, func(i, j int) bool { return matches[i].start < matches[j].start })
	var out bytes.Buffer
	out.Grow(len(src) + len(p.Prefix) + len(p.Suffix))
	out.WriteString(p.Prefix)
	pos := 0
	for _, m := range matches {
		if m.start < pos {
			return nil, fmt.Errorf("overlapping edits in main.js: %s", m.rule.Label)
		}
		out.WriteString(src[pos:m.start])
		out.WriteString(m.rule.After)
		pos = m.start + len(m.rule.Before)
	}
	out.WriteString(src[pos:])
	out.WriteString(p.Suffix)
	return out.Bytes(), nil
}

func prepareInterface(f *os.File, p *release) (*zip.Reader, []byte, error) {
	z, err := findInterface(f)
	if err != nil {
		return nil, nil, err
	}
	r, err := z.Open("main.js")
	if err != nil {
		return nil, nil, err
	}
	defer r.Close()
	const maxRendererSize = 128 << 20
	data, err := io.ReadAll(io.LimitReader(r, maxRendererSize+1))
	if err != nil {
		return nil, nil, err
	}
	if len(data) > maxRendererSize {
		return nil, nil, fmt.Errorf("main.js exceeds 128 MiB")
	}
	patched, err := patchRenderer(string(data), p)
	return z, patched, err
}

func renderTo(z *zip.Reader, out string, mainJS []byte) error {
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
		w, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
		if err != nil {
			return err
		}
		if entry.Name == "main.js" {
			_, err = w.Write(mainJS)
		} else {
			var r io.ReadCloser
			r, err = entry.Open()
			if err == nil {
				_, err = io.Copy(w, r)
				r.Close()
			}
		}
		if closeErr := w.Close(); err == nil {
			err = closeErr
		}
		if err != nil {
			return err
		}
	}
	return nil
}
