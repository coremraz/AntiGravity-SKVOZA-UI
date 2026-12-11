package main

import (
	"fmt"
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
func notice(msg string, failed bool) {
	icon := uintptr(0x40)
	if failed {
		icon = 0x10
	}
	body, _ := syscall.UTF16PtrFromString(msg)
	title, _ := syscall.UTF16PtrFromString("AntiGravity-SKVOZA-UI")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), icon)
}
