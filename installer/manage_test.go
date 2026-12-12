package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func fixture(t *testing.T) (string, string, receipt) {
	t.Helper()
	root := filepath.Join(t.TempDir(), "Antigravity")
	s := stateDir(root, "3.1.0")
	ready := slot(s, "ready")
	for _, p := range []string{root, ready} {
		if e := os.MkdirAll(p, 0755); e != nil {
			t.Fatal(e)
		}
	}
	write := func(p, value string) {
		if e := os.WriteFile(filepath.Join(p, "sample"), []byte(value), 0644); e != nil {
			t.Fatal(e)
		}
	}
	write(root, "stock")
	write(ready, "patched")
	a, e := tree(root)
	if e != nil {
		t.Fatal(e)
	}
	b, e := tree(ready)
	if e != nil {
		t.Fatal(e)
	}
	r := receipt{root, a, b}
	data, _ := json.Marshal(r)
	if e = os.WriteFile(filepath.Join(s, "record.json"), data, 0600); e != nil {
		t.Fatal(e)
	}
	return root, s, r
}
func TestRollbackAndDrift(t *testing.T) {
	root, s, r := fixture(t)
	if e := activate(root, s, r); e != nil {
		t.Fatal(e)
	}
	extra := filepath.Join(root, "new-user-file")
	if e := os.WriteFile(extra, []byte("keep"), 0644); e != nil {
		t.Fatal(e)
	}
	if uninstall(root, s, r) == nil || !exists(extra) {
		t.Fatal("uninstall discarded a change")
	}
	if e := os.Remove(extra); e != nil {
		t.Fatal(e)
	}
	if e := uninstall(root, s, r); e != nil {
		t.Fatal(e)
	}
	if exists(s) || matches(root, r.Original) != nil {
		t.Fatal("original not fully restored")
	}
}
func TestInterruptedSwap(t *testing.T) {
	for _, finish := range []bool{false, true} {
		root, s, r := fixture(t)
		if e := os.Rename(root, slot(s, "original")); e != nil {
			t.Fatal(e)
		}
		if finish {
			if e := activate(root, s, r); e != nil {
				t.Fatal(e)
			}
			if e := os.Rename(root, slot(s, "removed")); e != nil {
				t.Fatal(e)
			}
		}
		if e := uninstall(root, s, r); e != nil {
			t.Fatal(e)
		}
		if e := matches(root, r.Original); e != nil {
			t.Fatal(e)
		}
	}
}
func TestCompiledRules(t *testing.T) {
	p, err := payload()
	if err != nil || len(p.ShellRules) != 4 || len(p.Modules) != 2 || len(p.UIRules) == 0 || len(p.UIDependencies) == 0 {
		t.Fatal("missing renderer or shell rules", err)
	}
}

func TestPendingVersionWithOlderBackup(t *testing.T) {
	root, state, _ := fixture(t)
	old := stateDir(root, "2.39.0")
	if err := os.MkdirAll(slot(old, "original"), 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.Rename(root, slot(state, "original")); err != nil {
		t.Fatal(err)
	}
	if got, err := pendingBackup(root); err != nil || got != state {
		t.Fatalf("wrong interrupted backup %q: %v", got, err)
	}
}
