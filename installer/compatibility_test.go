package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func testAsar(t *testing.T, version string) []byte {
	t.Helper()
	pkg := []byte(fmt.Sprintf(`{"version":%q}`, version))
	header := []byte(fmt.Sprintf(`{"files":{"package.json":{"size":%d,"offset":"0"}}}`, len(pkg)))
	padded := uint32((len(header) + 3) &^ 3)
	var out bytes.Buffer
	if err := binary.Write(&out, binary.LittleEndian, [4]uint32{4, padded + 8, padded + 4, uint32(len(header))}); err != nil {
		t.Fatal(err)
	}
	out.Write(header)
	out.Write(make([]byte, int(padded)-len(header)))
	out.Write(pkg)
	return out.Bytes()
}

func TestIncompatibleInstallStopsBeforeBackup(t *testing.T) {
	p, err := payload()
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		label, version, guidance string
		data                     []byte
	}{
		{"same version", "2.39.0", "version matches", testAsar(t, "2.39.0")},
		{"other version", "2.38.0", "built for your version", testAsar(t, "2.38.0")},
		{"truncated archive", "unknown", "official Antigravity App", []byte("damaged")},
	} {
		t.Run(tc.label, func(t *testing.T) {
			root := filepath.Join(t.TempDir(), "Antigravity")
			if err := os.MkdirAll(resources(root), 0755); err != nil {
				t.Fatal(err)
			}
			asar := filepath.Join(resources(root), "app.asar")
			if err := os.WriteFile(asar, tc.data, 0644); err != nil {
				t.Fatal(err)
			}
			err := install(root, p, "")
			if err == nil {
				t.Fatal("incompatible installation accepted")
			}
			for _, detail := range []string{root, "Version in app.asar: " + tc.version, hash(tc.data), p.Stock, tc.guidance, stockReleaseURL} {
				if !strings.Contains(err.Error(), detail) {
					t.Errorf("missing %q in %v", detail, err)
				}
			}
			if got, err := fileHash(asar); err != nil || got != hash(tc.data) || exists(stateDir(root)) {
				t.Fatal("compatibility check modified the installation")
			}
		})
	}
}
