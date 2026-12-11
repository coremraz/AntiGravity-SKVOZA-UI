//go:build darwin || linux

package main

import (
	"fmt"
	"os"
	"path/filepath"
	"syscall"
)

func lock(root string) (func(), error) {
	f, e := os.Open(filepath.Dir(root))
	if e != nil {
		return nil, e
	}
	if e = syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); e != nil {
		f.Close()
		return nil, fmt.Errorf("installer is busy or directory cannot be locked: %w", e)
	}
	return func() { f.Close() }, nil
}
func notice(text string, failed bool) {}
