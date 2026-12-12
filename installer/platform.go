package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
)

func resources(root string) string {
	if runtime.GOOS == "darwin" {
		return filepath.Join(root, "Contents", "Resources")
	}
	return filepath.Join(root, "resources")
}
func server(root string) string {
	name := "language_server"
	if runtime.GOOS == "windows" {
		name += ".exe"
	}
	return filepath.Join(resources(root), "bin", name)
}
func program(root string) string {
	switch runtime.GOOS {
	case "darwin":
		return filepath.Join(root, "Contents", "MacOS", "Antigravity")
	case "windows":
		return filepath.Join(root, "Antigravity.exe")
	default:
		return filepath.Join(root, "antigravity")
	}
}
func appPath(given string) (string, error) {
	home, _ := os.UserHomeDir()
	var options []string
	if given != "" {
		options = []string{given}
	} else {
		switch runtime.GOOS {
		case "windows":
			options = []string{filepath.Join(os.Getenv("LOCALAPPDATA"), "Programs", "antigravity"), filepath.Join(os.Getenv("ProgramFiles"), "Antigravity")}
		case "darwin":
			options = []string{"/Applications/Antigravity.app", filepath.Join(home, "Applications", "Antigravity.app")}
		default:
			if exe, e := exec.LookPath("antigravity"); e == nil {
				if real, e := filepath.EvalSymlinks(exe); e == nil {
					options = append(options, filepath.Dir(real))
				}
			}
			options = append(options, "/opt/Antigravity", "/opt/antigravity", "/usr/lib/antigravity", filepath.Join(home, ".local", "opt", "Antigravity"))
			if wd, e := os.Getwd(); e == nil {
				options = append(options, wd)
			}
		}
	}
	for _, s := range options {
		root, e := filepath.Abs(s)
		if e != nil {
			continue
		}
		if info, e := os.Stat(root); e == nil && !info.IsDir() {
			root = filepath.Dir(root)
			if runtime.GOOS == "darwin" && filepath.Base(root) == "MacOS" {
				root = filepath.Dir(filepath.Dir(root))
			}
		}
		if root == filepath.Dir(root) {
			continue
		}
		if real, e := filepath.EvalSymlinks(root); e == nil {
			root = real
		}
		if regular(program(root)) && regular(filepath.Join(resources(root), "app.asar")) {
			return root, nil
		}
		if !exists(root) {
			state, err := pendingBackup(root)
			if err == nil && state != "" {
				return root, nil
			}
		}
	}
	return "", fmt.Errorf("Antigravity App installation not found. Use --app with the installed application directory (.app on macOS). Antigravity IDE is a separate product. Official App download: %s", stockReleaseURL)
}
func regular(s string) bool { i, e := os.Stat(s); return e == nil && i.Mode().IsRegular() }
func exists(s string) bool  { _, e := os.Lstat(s); return !os.IsNotExist(e) }
func command(name string, args ...string) error {
	b, e := exec.Command(name, args...).CombinedOutput()
	if e != nil {
		return fmt.Errorf("%s: %w: %s", filepath.Base(name), e, strings.TrimSpace(string(b)))
	}
	return nil
}
func inside(path, root string) bool {
	if runtime.GOOS == "windows" {
		path = strings.ToLower(path)
		root = strings.ToLower(root)
	}
	return strings.HasPrefix(path, root+string(os.PathSeparator))
}
func ensureClosed(root string) error {
	var names []string
	switch runtime.GOOS {
	case "windows":
		cmd := exec.Command("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "Get-Process -Name Antigravity,language_server -ErrorAction SilentlyContinue | ForEach-Object { if ($_.Path) { $_.Path } }; exit 0")
		b, e := cmd.Output()
		if e != nil {
			return e
		}
		names = strings.Split(string(b), "\n")
	case "darwin":
		b, e := exec.Command("/bin/ps", "-axo", "comm=").Output()
		if e != nil {
			return e
		}
		names = strings.Split(string(b), "\n")
	default:
		paths, e := filepath.Glob("/proc/[0-9]*/exe")
		if e != nil {
			return e
		}
		for _, p := range paths {
			v, e := os.Readlink(p)
			if e == nil {
				names = append(names, v)
			}
		}
	}
	for _, n := range names {
		if inside(strings.TrimSpace(n), root) {
			return fmt.Errorf("quit Antigravity completely, including its tray/menu-bar process, then run again")
		}
	}
	return nil
}
func copyApp(src, dst string) error {
	switch runtime.GOOS {
	case "darwin":
		return command("/usr/bin/ditto", src, dst)
	case "windows":
		c := exec.Command("robocopy.exe", src, dst, "/E", "/SL", "/SJ", "/COPY:DAT", "/DCOPY:DAT", "/R:1", "/W:1", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
		data, err := c.CombinedOutput()
		if err == nil || c.ProcessState != nil && c.ProcessState.ExitCode() >= 0 && c.ProcessState.ExitCode() < 8 {
			return nil
		}
		return fmt.Errorf("copy failed: %w %s", err, data)
	default:
		return command("cp", "-a", "--", src, dst)
	}
}
func macIdentity(given string) (string, error) {
	out, err := exec.Command("/usr/bin/security", "find-identity", "-v", "-p", "codesigning").Output()
	if err != nil {
		return "", err
	}
	for _, line := range strings.Split(string(out), "\n") {
		fields := strings.Fields(line)
		if len(fields) < 3 || len(fields[1]) != 40 {
			continue
		}
		name := strings.Join(fields[2:], " ")
		if !(strings.Contains(name, "Developer ID Application:") || strings.Contains(name, "Apple Development:")) {
			continue
		}
		if given == "" || strings.EqualFold(fields[1], given) || strings.Trim(name, "\"") == given {
			return fields[1], nil
		}
	}
	return "", fmt.Errorf("no matching Apple Development or Developer ID Application signing identity in Keychain; add your identity or select it with --identity")
}
func macho(path string) bool {
	f, e := os.Open(path)
	if e != nil {
		return false
	}
	defer f.Close()
	var b [8]byte
	if _, e = io.ReadFull(f, b[:]); e != nil {
		return false
	}
	switch binary.BigEndian.Uint32(b[:4]) {
	case 0xfeedface, 0xcefaedfe, 0xfeedfacf, 0xcffaedfe:
		return true
	case 0xcafebabe, 0xcafebabf:
		return binary.BigEndian.Uint32(b[4:]) < 32
	}
	return false
}
func macSign(root, identity string, asar []byte) error {
	n := binary.LittleEndian.Uint32(asar[12:16])
	plist := filepath.Join(root, "Contents", "Info.plist")
	err := command("/usr/libexec/PlistBuddy", "-c", "Set :ElectronAsarIntegrity:Resources/app.asar:hash "+hash(asar[16:16+n]), plist)
	if err != nil {
		return err
	}
	var objects []string
	err = filepath.WalkDir(root, func(p string, d fs.DirEntry, e error) error {
		if e != nil {
			return e
		}
		if d.Type()&os.ModeSymlink != 0 {
			return nil
		}
		if d.IsDir() {
			switch filepath.Ext(p) {
			case ".app", ".framework", ".xpc", ".appex":
				objects = append(objects, p)
			}
		} else if d.Type().IsRegular() && !inside(p, filepath.Join(resources(root), "local-ui")) && macho(p) {
			objects = append(objects, p)
		}
		return nil
	})
	if err != nil {
		return err
	}
	sort.SliceStable(objects, func(i, j int) bool { return len(objects[i]) > len(objects[j]) })
	for _, p := range objects {
		args := []string{"--force", "--sign", identity, "--timestamp=none"}
		if out, e := exec.Command("/usr/bin/codesign", "--display", p).CombinedOutput(); e == nil && !bytes.Contains(out, []byte("not signed")) {
			args = append(args, "--preserve-metadata=identifier,entitlements,flags,runtime")
		}
		if err := command("/usr/bin/codesign", append(args, p)...); err != nil {
			return err
		}
	}
	return command("/usr/bin/codesign", "--verify", "--deep", "--strict", root)
}
