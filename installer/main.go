package main

import (
	"bufio"
	"errors"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
)

var errRunning = errors.New("quit Antigravity completely, including its tray/menu-bar process, then run again")
var errIncompatible = errors.New("incompatible installation")

func autoPauseFile(root string) string {
	if runtime.GOOS != "windows" || os.Getenv("LOCALAPPDATA") == "" {
		return ""
	}
	dir := filepath.Join(os.Getenv("LOCALAPPDATA"), "AntiGravity-SKVOZA-UI", "Auto")
	target, err := os.ReadFile(filepath.Join(dir, "target.txt"))
	if err != nil || !strings.EqualFold(string(target), root) {
		return ""
	}
	return filepath.Join(dir, "paused")
}

func run(args []string) (string, error) {
	exe, _ := os.Executable()
	name := strings.ToLower(filepath.Base(exe))
	mode := "install"
	if strings.Contains(name, "uninstall") {
		mode = "uninstall"
	}
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		mode = args[0]
		args = args[1:]
	}
	if mode != "install" && mode != "uninstall" && mode != "check" {
		return "", fmt.Errorf("use install, uninstall or check")
	}
	f := flag.NewFlagSet("AntiGravity-SKVOZA-UI "+mode, flag.ContinueOnError)
	automatic := f.Bool("automatic", false, "only install on a closed, compatible application")
	app := f.String("app", "", "installed Antigravity directory or .app")
	identity := f.String("identity", "", "macOS signing identity (SHA-1 or exact name)")
	if e := f.Parse(args); e != nil {
		return "", e
	}
	if *automatic && (mode != "install" || *app == "") {
		return "", fmt.Errorf("automatic install needs an explicit app")
	}
	if f.NArg() != 0 {
		return "", fmt.Errorf("unexpected argument; use --app \"path\"")
	}
	root, e := appPath(*app)
	if e != nil && *app == "" {
		if st, se := os.Stdin.Stat(); se == nil && st.Mode()&os.ModeCharDevice != 0 {
			fmt.Print("Path to your installed Antigravity Desktop: ")
			s, _ := bufio.NewReader(os.Stdin).ReadString('\n')
			s = strings.Trim(strings.TrimSpace(s), "\"")
			if s != "" {
				root, e = appPath(s)
			}
		}
	}
	if e != nil {
		return "", e
	}
	unlock, e := lock(root)
	if e != nil {
		return "", e
	}
	defer unlock()
	pause := autoPauseFile(root)
	if *automatic {
		if pause == "" || exists(pause) || !exists(root) {
			return "", fmt.Errorf("automatic patching is not enabled for this app")
		}
		if e = ensureClosed(root); e != nil {
			return "", e
		}
	}
	if mode == "uninstall" && pause != "" {
		if e = os.WriteFile(pause, []byte("Uninstall requested\n"), 0600); e != nil {
			return "", e
		}
	}
	p, e := payload()
	if e != nil {
		return "", e
	}
	var version, state string
	if exists(root) {
		version, e = installedVersion(root)
		if e != nil {
			return "", e
		}
		state = stateDir(root, version)
	} else {
		state, e = pendingBackup(root)
		if e != nil {
			return "", e
		}
		if state == "" {
			return "", fmt.Errorf("missing application and no interrupted operation for %s", root)
		}
	}
	if exists(state) {
		if *automatic {
			return "", fmt.Errorf("%w: existing backup for this app, run Check", errIncompatible)
		}
		r, e := receiptAt(state, root)
		if e != nil {
			return "", e
		}
		if mode == "uninstall" {
			if e = ensureClosed(root); e != nil {
				return "", e
			}
			if e = uninstall(root, state, r); e != nil {
				return "", e
			}
			return "Original Antigravity restored: " + root, nil
		}
		if exists(root) && exists(slot(state, "original")) {
			if exists(slot(state, "ready")) || exists(slot(state, "removed")) {
				return "", fmt.Errorf("interrupted operation; run Uninstall")
			}
			if e = matches(root, r.Installed); e != nil {
				return "", e
			}
			return "UI patch is installed: " + root, nil
		}
		if mode == "check" {
			return "", fmt.Errorf("interrupted operation; run Install to finish or Uninstall to restore")
		}
		if e = ensureClosed(root); e != nil {
			return "", e
		}
		if e = activate(root, state, r); e != nil {
			return "", e
		}
	} else {
		if mode == "uninstall" {
			return "No UI patch backup for " + root, nil
		}
		if mode == "check" {
			if e = checkCompatible(root, p); e != nil {
				return "", e
			}
			return "Compatible Antigravity Desktop " + version + ": " + root, nil
		}
		fmt.Println("Checking Antigravity", version, "in", root)
		if e = install(root, p, *identity, version); e != nil {
			return "", e
		}
	}
	return "UI patch installed. Start Antigravity normally.\n" + root + "\nOriginal backup: " + slot(state, "original"), nil
}
func main() {
	msg, e := run(os.Args[1:])
	if e != nil {
		msg = e.Error()
		fmt.Fprintln(os.Stderr, msg)
	} else {
		fmt.Println(msg)
	}
	if runtime.GOOS == "windows" && len(os.Args) == 1 {
		notice(msg, e != nil)
	}
	if errors.Is(e, errRunning) {
		os.Exit(3)
	}
	if errors.Is(e, errIncompatible) {
		os.Exit(4)
	}
	if e != nil {
		os.Exit(1)
	}
}
