package main

import (
	"fmt"
	"os/exec"
	"strings"
	"syscall"
	"unsafe"
)

func lock(root string) (func(), error) {
	k := syscall.NewLazyDLL("kernel32.dll")
	id, _ := syscall.UTF16PtrFromString("Global\\AntigravityUIPatch-" + hash([]byte(strings.ToLower(root))))
	h, _, e := k.NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(id)))
	if h == 0 {
		return nil, e
	}
	w, _, _ := k.NewProc("WaitForSingleObject").Call(h, 0)
	if w != 0 && w != 0x80 {
		k.NewProc("CloseHandle").Call(h)
		return nil, fmt.Errorf("another patch operation is running")
	}
	return func() { k.NewProc("ReleaseMutex").Call(h); k.NewProc("CloseHandle").Call(h) }, nil
}
func hideConsole(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
}

// Use a process snapshot instead of starting PowerShell on each deferred check.
func windowsProcesses() ([]string, error) {
	h, e := syscall.CreateToolhelp32Snapshot(syscall.TH32CS_SNAPPROCESS, 0)
	if e != nil {
		return nil, e
	}
	defer syscall.CloseHandle(h)
	var entry syscall.ProcessEntry32
	entry.Size = uint32(unsafe.Sizeof(entry))
	query := syscall.NewLazyDLL("kernel32.dll").NewProc("QueryFullProcessImageNameW")
	var names []string
	for e = syscall.Process32First(h, &entry); e == nil; e = syscall.Process32Next(h, &entry) {
		name := syscall.UTF16ToString(entry.ExeFile[:])
		if !strings.EqualFold(name, "Antigravity.exe") && !strings.EqualFold(name, "language_server.exe") {
			continue
		}
		process, err := syscall.OpenProcess(0x1000, false, entry.ProcessID)
		if err != nil {
			if err == syscall.Errno(87) {
				continue
			} // exited after the snapshot
			return nil, errRunning
		}
		buf := make([]uint16, 32768)
		size := uint32(len(buf))
		ok, _, _ := query.Call(uintptr(process), 0, uintptr(unsafe.Pointer(&buf[0])), uintptr(unsafe.Pointer(&size)))
		syscall.CloseHandle(process)
		if ok == 0 {
			return nil, errRunning
		}
		names = append(names, syscall.UTF16ToString(buf[:size]))
	}
	if e != syscall.ERROR_NO_MORE_FILES {
		return nil, e
	}
	return names, nil
}

func notice(msg string, failed bool) {
	icon := uintptr(0x40)
	if failed {
		icon = 0x10
	}
	body, _ := syscall.UTF16PtrFromString(msg)
	title, _ := syscall.UTF16PtrFromString("AntiGravity-SKVOZA-UI")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), icon)
}
