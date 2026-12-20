package main

import (
	"archive/zip"
	"bytes"
	"encoding/binary"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func compatibleShell(t *testing.T, p *release, version string) []byte {
	t.Helper()
	original, err := parseShell(testAsar(t, version))
	if err != nil {
		t.Fatal(err)
	}
	files := map[string]any{"external.node": map[string]any{"unpacked": true, "size": 123}}
	original.files["dist"] = map[string]any{"files": files}
	names := map[string]bool{}
	for name := range p.ShellRules {
		names[name] = true
	}
	for name := range p.ShellDependencies {
		names[name] = true
	}
	for name := range names {
		rules := p.ShellRules[name]
		dependencies := p.ShellDependencies[name]
		lines := append([]string{"// existing downstream change"}, dependencies...)
		for _, rule := range rules {
			lines = append(lines, rule.Before)
		}
		entry := map[string]any{"executable": true}
		files[name] = entry
		original.store(entry, []byte(strings.Join(lines, "\r\n")))
	}
	raw, err := original.encode()
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

func TestPatchRepackedShell(t *testing.T) {
	p, err := payload()
	if err != nil {
		t.Fatal(err)
	}
	raw := compatibleShell(t, p, "9.81.0-beta.3")
	patched, err := patchShell(raw, p)
	if err != nil {
		t.Fatal(err)
	}
	got, err := parseShell(patched)
	if err != nil {
		t.Fatal(err)
	}
	targets := got.files["dist"].(map[string]any)["files"].(map[string]any)
	if targets["external.node"].(map[string]any)["unpacked"] != true {
		t.Fatal("unpacked entry lost")
	}
	for name, rules := range p.ShellRules {
		entry, data, err := got.read(targets, name)
		if err != nil {
			t.Fatal(err)
		}
		if entry["executable"] != true || !bytes.Contains(data, []byte("// existing downstream change")) || entry["integrity"].(map[string]any)["hash"] != hash(data) {
			t.Fatalf("lost changes, metadata, or integrity for %s", name)
		}
		for _, rule := range rules {
			if bytes.Count(data, []byte(rule.After)) != 1 {
				t.Fatalf("missing edit in %s", name)
			}
		}
	}
	for name, src := range p.Modules {
		_, data, err := got.read(targets, name)
		if err != nil || string(data) != src {
			t.Fatalf("incorrect module %s", name)
		}
	}
	if _, err := patchShell(patched, p); err == nil {
		t.Fatal("double patch accepted")
	}
}

func TestRelocatedRenderer(t *testing.T) {
	var buf bytes.Buffer
	writer := zip.NewWriter(&buf)
	if _, err := writer.Create("index.html"); err != nil {
		t.Fatal(err)
	}
	w, err := writer.Create("main.js")
	if err != nil {
		t.Fatal(err)
	}
	if _, err = w.Write([]byte("test")); err != nil {
		t.Fatal(err)
	}
	if err = writer.Close(); err != nil {
		t.Fatal(err)
	}
	bundle := buf.Bytes()
	p := &release{Renderers: []rendererProfile{{Marker: "test", Rules: []rendererRule{{Before: "test", After: "patched", Label: "test", Count: 1}}}}}
	path := filepath.Join(t.TempDir(), "server")
	if err = os.WriteFile(path, append(make([]byte, (1<<20)-len(bundle)+20), bundle...), 0600); err != nil {
		t.Fatal(err)
	}
	f, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	z, js, err := prepareInterface(f, p)
	if err != nil || len(z.File) != 2 || string(js) != "patched" {
		t.Fatal("relocated bundle missed", err)
	}
	p.Renderers[0].Rules[0].Before = "missing"
	if _, _, err := prepareInterface(f, p); err == nil {
		t.Fatal("unrelated bundle accepted")
	}
}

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
		label, guidance string
		data            []byte
	}{
		{"missing entry points", "missing dist/", testAsar(t, "9.81.0-beta.3")},
		{"unsafe version", "invalid version", testAsar(t, "2/../../outside")},
		{"truncated archive", "truncated ASAR", []byte("damaged")},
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
			version, err := installedVersion(root)
			if err == nil {
				err = install(root, p, "", version)
			}
			if err == nil {
				t.Fatal("incompatible installation accepted")
			}
			for _, detail := range []string{root, tc.guidance} {
				if !strings.Contains(err.Error(), detail) {
					t.Errorf("missing %q in %v", detail, err)
				}
			}
			if got, err := fileHash(asar); err != nil || got != hash(tc.data) || exists(stateDir(root, version)) {
				t.Fatal("compatibility check modified the installation")
			}
		})
	}
}

func TestIndependentRendererChanges(t *testing.T) {
	p := &release{
		Renderers: []rendererProfile{{
			Marker:       "chip",
			Rules:        []rendererRule{{"chip", "tagged", "file chip", 2}, {"code", "patched", "viewer", 1}},
			Dependencies: map[string][]string{"viewer": {"binding"}},
		}},
		Prefix: "[", Suffix: "]",
	}
	source := "binding chip unrelated code // release 82\nchip"
	got, err := patchRenderer(source, p)
	if err != nil || string(got) != "[binding tagged unrelated patched // release 82\ntagged]" {
		t.Fatal(string(got), err)
	}
	for _, changed := range []string{source + " code", strings.ReplaceAll(source, "binding", "newBinding"), strings.ReplaceAll(source, "chip", "other")} {
		if _, err := patchRenderer(changed, p); err == nil {
			t.Fatal("incompatible edit accepted", changed)
		}
	}
}

func rendererFixture(profile rendererProfile) string {
	var src strings.Builder
	for _, deps := range profile.Dependencies {
		src.WriteString(strings.Join(deps, "\n") + "\n")
	}
	for _, rule := range profile.Rules {
		src.WriteString(strings.Repeat(rule.Before+"\n", rule.Count))
	}
	return src.String()
}

func TestRendererSelection(t *testing.T) {
	p, err := payload()
	if err != nil {
		t.Fatal(err)
	}
	if _, err := patchRenderer("unknown bundle", p); err == nil {
		t.Fatal("unknown renderer accepted")
	}
	var checked2413 bool
	for i, profile := range p.Renderers {
		src := rendererFixture(profile)
		got, err := patchRenderer(src, p)
		if err != nil {
			t.Fatalf("profile %q: %v", profile.Marker, err)
		}
		if strings.Contains(profile.Marker, "function MQd(") {
			// Issue #1: 2.41.3 must use its own file API and hybrid viewer.
			checked2413 = true
			for _, snippet := range []string{"const local = Cx(file)", "MH(conversationId)", "agyDefaultPan", "agyMediaKind", "^[A-Za-z]"} {
				if !bytes.Contains(got, []byte(snippet)) {
					t.Fatalf("2.41.3 missing %q", snippet)
				}
			}
		}
		other := p.Renderers[(i+1)%len(p.Renderers)]
		for _, bad := range []string{
			src + other.Marker, src + profile.Marker, string(got),
			strings.ReplaceAll(src, profile.Dependencies["file references"][0], "changed"),
		} {
			if _, err := patchRenderer(bad, p); err == nil {
				t.Fatalf("invalid renderer accepted for %q", profile.Marker)
			}
		}
	}
	if !checked2413 {
		t.Fatal("missing renderer for issue #1")
	}
}

// Exercise the actual CLI with a future package version and an unrelated ZIP layout.
// No platform package, signing certificate, or running app is needed.
func TestCheckFollowsInstalledVersion(t *testing.T) {
	p, err := payload()
	if err != nil {
		t.Fatal(err)
	}
	root := filepath.Join(t.TempDir(), "Antigravity")
	write := func(path string, data []byte) {
		t.Helper()
		if err := os.MkdirAll(filepath.Dir(path), 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(path, data, 0755); err != nil {
			t.Fatal(err)
		}
	}
	write(program(root), []byte("desktop"))
	var buf bytes.Buffer
	w := zip.NewWriter(&buf)
	for name, data := range map[string]string{"index.html": "test", "main.js": rendererFixture(p.Renderers[0]), "asset.txt": "extra"} {
		file, err := w.Create(name)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := file.Write([]byte(data)); err != nil {
			t.Fatal(err)
		}
	}
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	write(server(root), append([]byte("server\n"), buf.Bytes()...))
	for _, version := range []string{"2.40.0", "9.81.0-beta.3"} {
		write(filepath.Join(resources(root), "app.asar"), compatibleShell(t, p, version))
		got, err := run([]string{"check", "--app", root})
		if err != nil || !strings.HasPrefix(got, "Compatible Antigravity Desktop "+version+":") {
			t.Fatalf("check %s: %s %v", version, got, err)
		}
		if exists(stateDir(root, version)) {
			t.Fatal("check created a backup")
		}
	}
}
