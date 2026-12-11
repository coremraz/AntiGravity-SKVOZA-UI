package main

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strconv"
)

const stockReleaseURL = "https://antigravity.google/releases/?tab=hub&version=2.39.0"

// The ASAR package version is diagnostic only. A binary delta requires the exact input hash.
func asarVersion(path string) string {
	f, err := os.Open(path)
	if err != nil {
		return ""
	}
	defer f.Close()
	var prefix [4]uint32
	if binary.Read(f, binary.LittleEndian, &prefix) != nil || prefix[0] != 4 ||
		prefix[1] < 8 || prefix[1] > 4<<20 || prefix[2] != prefix[1]-4 || prefix[3] > prefix[2]-4 {
		return ""
	}
	var header struct {
		Files map[string]json.RawMessage
	}
	if json.NewDecoder(io.LimitReader(f, int64(prefix[3]))).Decode(&header) != nil {
		return ""
	}
	var entry struct {
		Size   int64
		Offset string
	}
	if json.Unmarshal(header.Files["package.json"], &entry) != nil || entry.Size <= 0 || entry.Size > 1<<20 {
		return ""
	}
	offset, err := strconv.ParseUint(entry.Offset, 10, 48)
	if err != nil {
		return ""
	}
	r := io.NewSectionReader(f, 8+int64(prefix[1])+int64(offset), entry.Size)
	var pkg struct{ Version string }
	if json.NewDecoder(r).Decode(&pkg) != nil || len(pkg.Version) == 0 || len(pkg.Version) > 64 {
		return ""
	}
	for _, c := range pkg.Version {
		if !(c >= '0' && c <= '9' || c >= 'A' && c <= 'Z' || c >= 'a' && c <= 'z' || c == '.' || c == '+' || c == '-') {
			return ""
		}
	}
	return pkg.Version
}

func unsupportedShell(root, asar, got, want string) error {
	version := asarVersion(asar)
	hint := "Check that this folder contains the official Antigravity App 2.39.0. Select a different installation with --app."
	switch version {
	case "":
		version = "unknown"
	case "2.39.0":
		hint = "The version matches, but the archive differs from Google's verified build. Check the selected folder and any previous patch backup. Use the complete official App package if you need a clean copy."
	default:
		hint = "This patch targets Antigravity App 2.39.0. Select a compatible installation with --app, or use a patch built for your version."
	}
	return fmt.Errorf("Unsupported app.asar.\nInstallation: %s\nVersion in app.asar: %s\nFound SHA-256:    %s\nExpected SHA-256: %s\n%s\nOfficial release: %s", root, version, got, want, hint, stockReleaseURL)
}
