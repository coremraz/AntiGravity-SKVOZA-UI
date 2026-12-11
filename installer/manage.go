package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
)

type receipt struct{ Root, Original, Installed string }

func stateDir(root string) string {
	return filepath.Join(filepath.Dir(root), "."+filepath.Base(root)+".agy-ui-2.39.0")
}
func slot(dir, name string) string {
	if runtime.GOOS == "darwin" {
		name += ".app"
	}
	return filepath.Join(dir, name)
}
func tree(root string) (string, error) {
	h := sha256.New()
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, e error) error {
		if e != nil {
			return e
		}
		if p == root {
			return nil
		}
		rel, e := filepath.Rel(root, p)
		if e != nil {
			return e
		}
		i, e := d.Info()
		if e != nil {
			return e
		}
		mode := i.Mode()
		value := ""
		switch {
		case mode.IsRegular():
			value, e = fileHash(p)
		case mode&os.ModeSymlink != 0:
			value, e = os.Readlink(p)
		case mode.IsDir():
		default:
			return fmt.Errorf("unsupported special file %q", rel)
		}
		if e != nil {
			return e
		}
		fmt.Fprintf(h, "%d:%s:%o:%d:%s\n", len(rel), rel, mode, len(value), value)
		return nil
	})
	return fmt.Sprintf("%x", h.Sum(nil)), err
}
func matches(root, want string) error {
	got, e := tree(root)
	if e != nil {
		return e
	}
	if got != want {
		return fmt.Errorf("contents have changed at %s; the current version and backup have been preserved", root)
	}
	return nil
}
func receiptAt(state, root string) (receipt, error) {
	var r receipt
	info, e := os.Lstat(state)
	if e != nil {
		return r, e
	}
	if !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
		return r, fmt.Errorf("invalid backup directory")
	}
	b, e := os.ReadFile(filepath.Join(state, "record.json"))
	if e != nil {
		return r, e
	}
	if e = json.Unmarshal(b, &r); e != nil {
		return r, e
	}
	if r.Root != root || len(r.Original) != 64 || len(r.Installed) != 64 {
		return r, fmt.Errorf("backup does not belong to this installation")
	}
	return r, nil
}
func validStock(root string, p *release) error {
	asar := filepath.Join(resources(root), "app.asar")
	s, e := fileHash(asar)
	if e != nil {
		return e
	}
	if s == p.Shell {
		return fmt.Errorf("The SKVOZA UI patch is already present at %s. No installer receipt was found. Check the path to your original Antigravity installation before running Install or Uninstall", root)
	}
	if _, e := os.Lstat(filepath.Join(resources(root), "local-ui")); e == nil {
		return fmt.Errorf("A local-ui folder already exists at %s. Check whether you selected an earlier patched copy. Use --app to select your original installation", root)
	} else if !os.IsNotExist(e) {
		return e
	}
	if s != p.Stock {
		return unsupportedShell(root, asar, s, p.Stock)
	}
	f, e := os.Open(server(root))
	if e != nil {
		return e
	}
	defer f.Close()
	_, e = stockArchive(f, p)
	if e != nil {
		return e
	}
	if runtime.GOOS == "darwin" {
		return command("/usr/bin/codesign", "--verify", "--deep", "--strict", root)
	}
	return nil
}
func modify(root string, p *release, identity string) error {
	asar := filepath.Join(resources(root), "app.asar")
	old, e := os.ReadFile(asar)
	if e != nil {
		return e
	}
	if hash(old) != p.Stock {
		return fmt.Errorf("unexpected staged app.asar")
	}
	patched, e := delta(old, p.AsarOps, p.Shell)
	if e != nil {
		return e
	}
	f, e := os.Open(server(root))
	if e != nil {
		return e
	}
	defer f.Close()
	z, e := stockArchive(f, p)
	if e != nil {
		return e
	}
	if e = renderTo(z, filepath.Join(resources(root), "local-ui"), p); e != nil {
		return e
	}
	if e = os.WriteFile(asar, patched, 0644); e != nil {
		return e
	}
	if runtime.GOOS == "darwin" {
		return macSign(root, identity, patched)
	}
	return nil
}
func install(root string, p *release, identity string) error {
	if e := validStock(root, p); e != nil {
		return e
	}
	if runtime.GOOS == "darwin" {
		var e error
		identity, e = macIdentity(identity)
		if e != nil {
			return e
		}
	}
	if e := ensureClosed(root); e != nil {
		return e
	}
	fmt.Println("Preparing a local backup and verifying the patched application…")
	dir, e := os.MkdirTemp(filepath.Dir(root), ".agy-ui-stage-")
	if e != nil {
		return e
	}
	defer os.RemoveAll(dir)
	ready := slot(dir, "ready")
	if e = copyApp(root, ready); e != nil {
		return e
	}
	original, e := tree(root)
	if e != nil {
		return e
	}
	if e = matches(ready, original); e != nil {
		return fmt.Errorf("staged copy: %w", e)
	}
	if e = modify(ready, p, identity); e != nil {
		return e
	}
	changed, e := tree(ready)
	if e != nil {
		return e
	}
	r := receipt{root, original, changed}
	b, _ := json.Marshal(r)
	if e = os.WriteFile(filepath.Join(dir, "record.json"), b, 0600); e != nil {
		return e
	}
	if e = ensureClosed(root); e != nil {
		return e
	}
	if e = matches(root, original); e != nil {
		return e
	}
	state := stateDir(root)
	if e = os.Rename(dir, state); e != nil {
		return e
	}
	return activate(root, state, r)
}
func activate(root, state string, r receipt) error {
	original, ready := slot(state, "original"), slot(state, "ready")
	if !exists(ready) {
		return fmt.Errorf("staged application is missing; use Uninstall to restore the original")
	}
	if e := matches(ready, r.Installed); e != nil {
		return e
	}
	if exists(root) {
		if exists(original) {
			return fmt.Errorf("ambiguous installation state")
		}
		if e := matches(root, r.Original); e != nil {
			return e
		}
		if e := os.Rename(root, original); e != nil {
			return e
		}
	} else if e := matches(original, r.Original); e != nil {
		return e
	}
	if e := os.Rename(ready, root); e != nil {
		if back := os.Rename(original, root); back != nil {
			return fmt.Errorf("activation: %v; recovery: %w; run Uninstall again", e, back)
		}
		return e
	}
	return nil
}
func uninstall(root, state string, r receipt) error {
	original, removed := slot(state, "original"), slot(state, "removed")
	if !exists(original) {
		// Preparation was interrupted, or the original was already restored.
		if e := matches(root, r.Original); e != nil {
			return e
		}
		return os.RemoveAll(state)
	}
	if e := matches(original, r.Original); e != nil {
		return e
	}
	if exists(root) {
		if e := matches(root, r.Installed); e != nil {
			return e
		}
		if exists(removed) {
			return fmt.Errorf("unexpected rollback staging directory")
		}
		if e := os.Rename(root, removed); e != nil {
			return e
		}
	}
	if e := os.Rename(original, root); e != nil {
		if exists(removed) {
			if back := os.Rename(removed, root); back != nil {
				return fmt.Errorf("restore: %v; recovery: %w; run Uninstall again", e, back)
			}
		}
		return e
	}
	return os.RemoveAll(state)
}
