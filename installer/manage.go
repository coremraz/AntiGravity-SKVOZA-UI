package main

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
)

type receipt struct{ Root, Original, Installed string }

func stateDir(root, version string) string {
	return filepath.Join(filepath.Dir(root), "."+filepath.Base(root)+".agy-ui-"+version)
}

// Between the two renames the app (and therefore package.json) is absent.
// Only a pending swap has a ready or removed slot. Old backups have neither.
func pendingBackup(root string) (string, error) {
	entries, err := os.ReadDir(filepath.Dir(root))
	if err != nil {
		return "", err
	}
	prefix := "." + filepath.Base(root) + ".agy-ui-"
	var found string
	for _, entry := range entries {
		if !entry.IsDir() || !strings.HasPrefix(entry.Name(), prefix) {
			continue
		}
		state := filepath.Join(filepath.Dir(root), entry.Name())
		if !exists(slot(state, "ready")) && !exists(slot(state, "removed")) {
			continue
		}
		if _, err := receiptAt(state, root); err != nil {
			continue
		}
		if found != "" {
			return "", fmt.Errorf("multiple interrupted operations for %s", root)
		}
		found = state
	}
	return found, nil
}

func slot(dir, name string) string {
	if runtime.GOOS == "darwin" {
		name += ".app"
	}
	return filepath.Join(dir, name)
}
func tree(root string) (string, error) {
	// Compute independent file hashes concurrently. Preserve WalkDir order
	// when assembling the receipt, including for backups made by older releases.
	type entry struct {
		path, rel, value string
		mode             fs.FileMode
		err              error
	}
	var entries []entry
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
		item := entry{path: p, rel: rel, mode: i.Mode()}
		switch {
		case item.mode.IsRegular(), item.mode.IsDir():
		case item.mode&os.ModeSymlink != 0:
			item.value, e = os.Readlink(p)
		default:
			return fmt.Errorf("unsupported special file %q", rel)
		}
		if e != nil {
			return e
		}
		entries = append(entries, item)
		return nil
	})
	if err != nil {
		return "", err
	}
	jobs := make(chan *entry)
	var workers sync.WaitGroup
	for range min(3, runtime.GOMAXPROCS(0)) {
		workers.Add(1)
		go func() {
			defer workers.Done()
			for item := range jobs {
				item.value, item.err = fileHash(item.path)
			}
		}()
	}
	for i := range entries {
		if entries[i].mode.IsRegular() {
			jobs <- &entries[i]
		}
	}
	close(jobs)
	workers.Wait()
	h := sha256.New()
	for _, item := range entries {
		if item.err != nil {
			return "", item.err
		}
		fmt.Fprintf(h, "%d:%s:%o:%d:%s\n", len(item.rel), item.rel, item.mode, len(item.value), item.value)
	}
	return fmt.Sprintf("%x", h.Sum(nil)), nil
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
func checkCompatible(root string, p *release) error {
	if _, e := os.Lstat(filepath.Join(resources(root), "local-ui")); e == nil {
		return fmt.Errorf("A local-ui folder already exists at %s. Check whether you selected an earlier patched copy. Use --app to select your original installation", root)
	} else if !os.IsNotExist(e) {
		return e
	}
	if _, e := patchedShellAt(root, p); e != nil {
		return e
	}
	f, e := os.Open(server(root))
	if e != nil {
		return e
	}
	defer f.Close()
	_, _, e = prepareInterface(f, p)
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
	patched, e := patchedShellAt(root, p)
	if e != nil {
		return e
	}
	f, e := os.Open(server(root))
	if e != nil {
		return e
	}
	defer f.Close()
	z, mainJS, e := prepareInterface(f, p)
	if e != nil {
		return e
	}
	if e = renderTo(z, filepath.Join(resources(root), "local-ui"), mainJS); e != nil {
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
func install(root string, p *release, identity, version string) error {
	if e := checkCompatible(root, p); e != nil {
		var pathErr *os.PathError
		if errors.As(e, &pathErr) {
			return e
		}
		return fmt.Errorf("%w: %w", errIncompatible, e)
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
	fmt.Println("Preparing a local backup and verifying the patched application...")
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
	stagedVersion, e := installedVersion(ready)
	if e != nil {
		return e
	}
	if stagedVersion != version {
		return fmt.Errorf("Antigravity updated during installation; please retry")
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
	state := stateDir(root, version)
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
		if e := ensureClosed(root); e != nil {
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
