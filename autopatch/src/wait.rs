//! Temporary, event-driven exit wait. The installer remains responsible for
//! checking that the client is closed and the staged copy is compatible.
use super::{exclusive, guard, intervals, policy, read_state, save_state, Host, Windows, REV};
use std::{
    fs, io,
    os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle},
    path::{Path, PathBuf},
    process::Command,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use windows_sys::Win32::{
    Foundation::{HWND, INVALID_HANDLE_VALUE, WAIT_OBJECT_0, WAIT_TIMEOUT},
    System::{Diagnostics::ToolHelp::*, Threading::*},
    UI::WindowsAndMessaging::*,
};

const LOCK: &str = "wait.lock";

pub fn active(home: &Path) -> bool {
    exclusive(home, LOCK).is_err_and(|e| e.raw_os_error() == Some(32))
}

// Configuration holds the main lock and has already marked the task paused.
pub fn cancel(home: &Path) {
    for _ in 0..30 {
        if !active(home) {
            break;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
}

// Installed only on the background notification thread, never the main panel.
// Close the obsolete request automatically even if the user left it unanswered.
pub fn prompt(text: &str) {
    unsafe extern "system" fn dismiss(win: HWND, _: isize) -> i32 {
        let mut class = [0u16; 16];
        let count = GetClassNameW(win, class.as_mut_ptr(), class.len() as i32);
        if class[..count as usize]
            .iter()
            .copied()
            .eq("#32770".encode_utf16())
        {
            PostMessageW(win, WM_CLOSE, 0, 0);
        }
        1
    }
    unsafe extern "system" fn check(_: HWND, _: u32, _: usize, _: u32) {
        let Ok(dir) = super::local_dir() else { return };
        let home = dir.join("AntiGravity-SKVOZA-UI/Auto");
        if home.join("paused").exists() || read_state(&home.join("state.txt")).waiting == 0 {
            EnumThreadWindows(GetCurrentThreadId(), Some(dismiss), 0);
        }
    }
    unsafe {
        let timer = SetTimer(std::ptr::null_mut(), 0, 500, Some(check));
        super::dialog(text, MB_ICONINFORMATION);
        if timer != 0 {
            KillTimer(std::ptr::null_mut(), timer);
        }
    }
}

pub fn start(stamp: u64) -> io::Result<()> {
    Command::new(std::env::current_exe()?)
        .arg("--wait")
        .arg(stamp.to_string())
        .spawn()?;
    Ok(())
}

// A manual click while automation is enabled can transfer the wait to
// the background immediately, even with a long interval. Called under guard.
pub fn queue(host: &Windows) -> io::Result<()> {
    let home = &host.home;
    if home.join("paused").exists()
        || active(home)
        || fs::read_to_string(home.join("revision.txt")).unwrap_or_default() != REV.to_string()
        || Path::new(&fs::read_to_string(home.join("target.txt"))?) != host.root
    {
        return Ok(());
    }
    let stamp = host.fingerprint();
    if stamp == 0 {
        return Ok(());
    }
    let path = home.join("state.txt");
    let mut state = read_state(&path);
    state.waiting = stamp;
    state.done = 0;
    state.failed = 0;
    state.app_at = 0;
    save_state(&path, &state)?;
    start(stamp)
}

// Wait on a kernel handle for this installation only. Rescan on exit to
// include any remaining Chromium subprocesses and the language server.
pub fn running(root: &Path) -> bool {
    process(root).is_some()
}

fn process(root: &Path) -> Option<OwnedHandle> {
    let path = |name| {
        root.join(name)
            .to_string_lossy()
            .replace('/', "\\")
            .to_lowercase()
    };
    let exe = path("Antigravity.exe");
    let server = path("resources/bin/language_server.exe");
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snap == INVALID_HANDLE_VALUE {
            return None;
        }
        let snapshot = OwnedHandle::from_raw_handle(snap);
        let mut entry = PROCESSENTRY32W {
            dwSize: std::mem::size_of::<PROCESSENTRY32W>() as u32,
            ..Default::default()
        };
        let mut ok = Process32FirstW(snapshot.as_raw_handle(), &mut entry);
        while ok != 0 {
            let len = entry
                .szExeFile
                .iter()
                .position(|v| *v == 0)
                .unwrap_or(entry.szExeFile.len());
            let name = String::from_utf16_lossy(&entry.szExeFile[..len]);
            if name.eq_ignore_ascii_case("Antigravity.exe")
                || name.eq_ignore_ascii_case("language_server.exe")
            {
                let h = OpenProcess(
                    PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
                    0,
                    entry.th32ProcessID,
                );
                if !h.is_null() {
                    let handle = OwnedHandle::from_raw_handle(h);
                    let mut buf = vec![0u16; 32768];
                    let mut len = buf.len() as u32;
                    if QueryFullProcessImageNameW(h, PROCESS_NAME_WIN32, buf.as_mut_ptr(), &mut len)
                        != 0
                    {
                        let path = String::from_utf16_lossy(&buf[..len as usize]).to_lowercase();
                        if path == exe || path == server {
                            return Some(handle);
                        }
                    }
                }
            }
            ok = Process32NextW(snapshot.as_raw_handle(), &mut entry);
        }
    }
    None
}

pub fn after_exit(home: &Path, stamp: u64) -> io::Result<Vec<policy::Event>> {
    let _watch = exclusive(home, LOCK)?;
    let state_path = home.join("state.txt");
    let target = home.join("target.txt");
    let root = PathBuf::from(fs::read_to_string(&target)?);
    let current = || {
        stamp != 0
            && !home.join("paused").exists()
            && read_state(&state_path).waiting == stamp
            && fs::read_to_string(&target).is_ok_and(|s| Path::new(&s) == root)
            && fs::read_to_string(home.join("revision.txt")).is_ok_and(|s| s == REV.to_string())
    };
    if !current() {
        return Ok(vec![]);
    }
    let since = Instant::now();
    while let Some(proc) = process(&root) {
        loop {
            // Poll only for cancellation, not for process enumeration. When the
            // process exits the kernel wakes us immediately.
            match unsafe { WaitForSingleObject(proc.as_raw_handle(), 1000) } {
                WAIT_OBJECT_0 => break,
                WAIT_TIMEOUT if since.elapsed() < Duration::from_secs(3600) && current() => (),
                _ => return Ok(vec![]),
            }
        }
    }
    let _lock = guard(home)?;
    if !current() {
        return Ok(vec![]);
    }
    let mut state = read_state(&state_path);
    let mut host = Windows {
        root,
        home: home.to_owned(),
        events: vec![],
    };
    // Force only the local retry. Never advance the GitHub schedule here.
    state.app_at = 0;
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs();
    policy::check_app(&mut host, &mut state, now, intervals(home));
    save_state(&state_path, &state)?;
    Ok(host.events)
}
