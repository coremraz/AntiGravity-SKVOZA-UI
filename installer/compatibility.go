package main

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

const stockReleaseURL = "https://antigravity.google/releases/?tab=hub"

type replacement struct{ Before, After string }

// Keep unknown header fields and original payload offsets. Only patched entries
// point at newly appended data. Unrelated packed and unpacked files stay intact.
type shellArchive struct {
	header map[string]any
	files  map[string]any
	data   []byte
	added  []byte
}

func parseShell(raw []byte) (*shellArchive, error) {
	if len(raw) < 16 {
		return nil, fmt.Errorf("truncated ASAR header")
	}
	size := int64(binary.LittleEndian.Uint32(raw[4:8]))
	length := int64(binary.LittleEndian.Uint32(raw[12:16]))
	if binary.LittleEndian.Uint32(raw[:4]) != 4 || size < 8 || size > int64(len(raw))-8 ||
		int64(binary.LittleEndian.Uint32(raw[8:12])) != size-4 || length > size-8 {
		return nil, fmt.Errorf("invalid ASAR header lengths")
	}
	var header map[string]any
	decoder := json.NewDecoder(bytes.NewReader(raw[16 : 16+length]))
	decoder.UseNumber()
	if err := decoder.Decode(&header); err != nil {
		return nil, err
	}
	files, ok := header["files"].(map[string]any)
	if !ok {
		return nil, fmt.Errorf("missing ASAR file table")
	}
	return &shellArchive{header: header, files: files, data: raw[8+size:]}, nil
}

func (a *shellArchive) read(files map[string]any, name string) (map[string]any, []byte, error) {
	entry, ok := files[name].(map[string]any)
	if !ok {
		return nil, nil, fmt.Errorf("missing packed file %s", name)
	}
	pos, _ := entry["offset"].(string)
	size, _ := entry["size"].(json.Number)
	start, e := strconv.ParseUint(pos, 10, 63)
	n, ne := size.Int64()
	if entry["unpacked"] == true || entry["link"] != nil || e != nil || ne != nil || n < 0 ||
		start > uint64(len(a.data)) || uint64(n) > uint64(len(a.data))-start {
		return nil, nil, fmt.Errorf("invalid packed file %s", name)
	}
	return entry, a.data[start : start+uint64(n)], nil
}

func (a *shellArchive) store(entry map[string]any, data []byte) {
	const block = 4 << 20
	blocks := make([]string, 0)
	for i := 0; i < len(data); i += block {
		blocks = append(blocks, hash(data[i:min(i+block, len(data))]))
	}
	entry["offset"] = strconv.Itoa(len(a.data) + len(a.added))
	entry["size"] = len(data)
	entry["integrity"] = map[string]any{"algorithm": "SHA256", "hash": hash(data), "blockSize": block, "blocks": blocks}
	a.added = append(a.added, data...)
}

func (a *shellArchive) encode() ([]byte, error) {
	header, err := json.Marshal(a.header)
	if err != nil {
		return nil, err
	}
	padded := (len(header) + 3) &^ 3
	out := make([]byte, 16+padded, 16+padded+len(a.data)+len(a.added))
	for i, v := range []int{4, padded + 8, padded + 4, len(header)} {
		binary.LittleEndian.PutUint32(out[4*i:], uint32(v))
	}
	copy(out[16:], header)
	out = append(out, a.data...)
	return append(out, a.added...), nil
}

// The version identifies a backup, never the patch recipe. It is a path component.
var versionPattern = regexp.MustCompile("^[0-9][0-9A-Za-z.+_-]{0,95}$")

func installedVersion(root string) (string, error) {
	path := filepath.Join(resources(root), "app.asar")
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	a, err := parseShell(raw)
	if err != nil {
		return "", fmt.Errorf("%s: %w", path, err)
	}
	_, pkg, err := a.read(a.files, "package.json")
	if err != nil {
		return "", err
	}
	var meta struct{ Version string }
	if err = json.Unmarshal(pkg, &meta); err != nil {
		return "", fmt.Errorf("invalid package.json: %w", err)
	}
	if !versionPattern.MatchString(meta.Version) || strings.HasSuffix(meta.Version, ".") {
		return "", fmt.Errorf("invalid version in %s package.json", path)
	}
	return meta.Version, nil
}

func patchShell(raw []byte, p *release) ([]byte, error) {
	a, err := parseShell(raw)
	if err != nil {
		return nil, err
	}
	dir, _ := a.files["dist"].(map[string]any)
	files, _ := dir["files"].(map[string]any)
	if files == nil {
		return nil, fmt.Errorf("missing dist/ in app.asar")
	}
	for name, keys := range p.ShellDependencies {
		_, src, err := a.read(files, name)
		if err != nil {
			return nil, err
		}
		if err := checkBindings(string(src), "dist/"+name, keys); err != nil {
			return nil, err
		}
	}
	for name := range p.Modules {
		if _, ok := files[name]; ok {
			return nil, fmt.Errorf("dist/%s already exists; check for a previous patch", name)
		}
	}

	// Stable ordering also makes two installs on identical input reproducible.
	names := make([]string, 0, len(p.ShellRules)+len(p.Modules))
	for name := range p.ShellRules {
		names = append(names, name)
	}
	for name := range p.Modules {
		names = append(names, name)
	}
	sort.Strings(names)
	for _, name := range names {
		if module, ok := p.Modules[name]; ok {
			entry := map[string]any{}
			files[name] = entry
			a.store(entry, []byte(module))
			continue
		}
		entry, src, err := a.read(files, name)
		if err != nil {
			return nil, err
		}
		text := string(src)
		for _, change := range p.ShellRules[name] {
			if strings.Contains(text, change.After) || strings.Count(text, change.Before) != 1 {
				return nil, fmt.Errorf("dist/%s: expected one unpatched occurrence of %q", name, change.Before)
			}
			text = strings.Replace(text, change.Before, change.After, 1)
		}
		a.store(entry, []byte(text))
	}
	return a.encode()
}

func patchedShellAt(root string, p *release) ([]byte, error) {
	asar := filepath.Join(resources(root), "app.asar")
	// The staged copy preserves symlinks. Writes must stay inside that copy.
	for path := asar; path != root; path = filepath.Dir(path) {
		info, err := os.Lstat(path)
		if err != nil {
			return nil, err
		}
		if info.Mode()&os.ModeSymlink != 0 || (path == asar && !info.Mode().IsRegular()) {
			return nil, fmt.Errorf("expected a local application file at %s", path)
		}
	}
	raw, err := os.ReadFile(asar)
	if err != nil {
		return nil, err
	}
	patched, err := patchShell(raw, p)
	if err != nil {
		return nil, fmt.Errorf("%s: %w", asar, err)
	}
	return patched, nil
}
