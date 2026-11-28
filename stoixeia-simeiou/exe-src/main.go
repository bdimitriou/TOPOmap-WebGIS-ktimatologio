// Στοιχεία Σημείου ΕΓΣΑ87: γράφει την ενσωματωμένη σελίδα σε φάκελο του χρήστη και την ανοίγει στον προεπιλεγμένο browser.
package main

import (
	_ "embed"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"unsafe"
)

//go:embed page.html
var page []byte

func msg(text string) {
	u := syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW")
	t, _ := syscall.UTF16PtrFromString(text)
	c, _ := syscall.UTF16PtrFromString("Στοιχεία Σημείου ΕΓΣΑ87")
	u.Call(0, uintptr(unsafe.Pointer(t)), uintptr(unsafe.Pointer(c)), 0x10)
}

func main() {
	base, err := os.UserCacheDir() // %LOCALAPPDATA%
	if err != nil {
		base = os.TempDir()
	}
	dir := filepath.Join(base, "StoixeiaSimeiouEGSA87")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		msg("Δεν δημιουργήθηκε ο φάκελος:\n" + err.Error())
		return
	}
	f := filepath.Join(dir, "Stoixeia_Simeiou_EGSA87.html")
	if err := os.WriteFile(f, page, 0o644); err != nil {
		msg("Δεν γράφτηκε το αρχείο:\n" + err.Error())
		return
	}
	cmd := exec.Command("rundll32", "url.dll,FileProtocolHandler", f)
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
	if err := cmd.Start(); err != nil {
		msg("Δεν άνοιξε ο browser. Ανοίξτε χειροκίνητα το:\n" + f)
	}
}
