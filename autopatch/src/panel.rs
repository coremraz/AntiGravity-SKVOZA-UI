// This module is entered only on an interactive launch. Scheduled --tick
// invocations never register a window or initialize the graphics subsystem.
use super::{
    active, configure, disable, enable, intervals, native, paint, policy, show, tr, Attempt, Host,
    Windows, REV,
};
use std::{
    fs, io,
    path::{Path, PathBuf},
    ptr::{null, null_mut},
    thread,
};
use windows_sys::{
    core::w,
    Win32::{
        Foundation::*,
        Graphics::{
            Dwm::*,
            Gdi::*,
            GdiPlus::{GdiplusShutdown, GdiplusStartup, GdiplusStartupInput},
        },
        Storage::FileSystem::*,
        System::{Com::*, LibraryLoader::GetModuleHandleW},
        UI::{Controls::*, HiDpi::*, Input::KeyboardAndMouse::*, Shell::*, WindowsAndMessaging::*},
    },
};

pub const PATCH: i32 = 101;
pub const AUTO: i32 = 102;
pub const APP: i32 = 103;
pub const GITHUB: i32 = 104;
pub const TG: i32 = 105;
pub const VPN: i32 = 106;
pub const FOLDER: i32 = 107;
pub const CHECK: i32 = 108;
pub const WIDTH: i32 = 408;
pub const HEIGHT: i32 = 418;
const ACTION: u32 = WM_APP + 1;
const DONE: u32 = WM_APP + 2;
const RESCALE: u32 = WM_APP + 3;
const CONTROLS: [(i32, i32, i32, i32, i32); 8] = [
    (PATCH, 24, 90, 360, 44),
    (AUTO, 24, 163, 360, 46),
    (APP, 268, 214, 116, 38),
    (GITHUB, 268, 260, 116, 38),
    (CHECK, 24, 310, 360, 38),
    (TG, 19, 368, 132, 40),
    (VPN, 228, 368, 161, 40),
    (FOLDER, 346, 26, 38, 38),
];

pub fn wide(text: &str) -> Vec<u16> {
    text.encode_utf16().chain([0]).collect()
}
pub fn px(n: i32, dpi: u32) -> i32 {
    (n * dpi as i32 + 48) / 96
}

pub struct View {
    pub dpi: u32,
    pub installed: bool,
    pub enabled: bool,
    pub prefs: policy::Intervals,
    pub version: String,
    pub valid: bool,
    pub working: bool,
    pub message: String,
    pub warning: bool,
    pub hot: i32,
    pub legacy: bool,
    pub queued: bool,
}
impl View {
    pub fn label(&self, id: i32) -> String {
        match id {
            PATCH if self.working => tr("Подождите…", "Working…"),
            PATCH if self.queued => tr("Отменить ожидание", "Cancel waiting"),
            PATCH if !self.valid => tr("Выбрать папку Antigravity", "Choose Antigravity folder"),
            PATCH if self.installed => tr("Снять патч", "Remove patch"),
            PATCH => tr("Пропатчить сейчас", "Patch now"),
            AUTO => {
                return format!(
                    "{} · {}",
                    tr("Автопатчер", "AutoPatch"),
                    if self.enabled {
                        tr("Вкл.", "On")
                    } else {
                        tr("Выкл.", "Off")
                    }
                )
            }
            APP => return format!("Antigravity · {}", duration(self.prefs.app_minutes)),
            GITHUB => return format!("GitHub · {}", duration(self.prefs.github_minutes)),
            CHECK if self.legacy => {
                return format!(
                    "{} r{REV}",
                    tr("Обновить автопатчер до", "Upgrade AutoPatch to")
                )
            }
            CHECK => tr("Проверить GitHub сейчас", "Check GitHub now"),
            TG => "@cors_ai",
            VPN => tr("СКВОЗА VPN", "SKVOZA VPN"),
            FOLDER => tr("Выбрать папку приложения", "Select application folder"),
            _ => "",
        }
        .into()
    }
    pub fn status(&self) -> &str {
        if !self.message.is_empty() {
            return &self.message;
        }
        if !self.valid {
            return tr("Приложение не найдено", "App not found");
        }
        if self.installed {
            tr("Патч установлен", "Patch installed")
        } else {
            tr("Патч не установлен", "Patch not installed")
        }
    }
}
pub fn duration(n: u32) -> String {
    let (value, unit) = if n < 60 {
        (n, tr("мин", "min"))
    } else {
        (n / 60, tr("ч", "hr"))
    };
    format!("{value} {unit}")
}

unsafe fn version(path: &Path) -> String {
    let path = wide(&path.join("Antigravity.exe").to_string_lossy());
    let size = GetFileVersionInfoSizeW(path.as_ptr(), null_mut());
    if size == 0 || size > 1024 * 1024 {
        return String::new();
    }
    let mut buffer = vec![0u32; (size as usize).div_ceil(4)];
    let mut data = null_mut();
    let mut len = 0u32;
    if GetFileVersionInfoW(path.as_ptr(), 0, size, buffer.as_mut_ptr().cast()) == 0
        || VerQueryValueW(buffer.as_ptr().cast(), w!("\\"), &mut data, &mut len) == 0
        || data.is_null()
        || len < std::mem::size_of::<VS_FIXEDFILEINFO>() as u32
    {
        return String::new();
    }
    let info = std::ptr::read_unaligned(data.cast::<VS_FIXEDFILEINFO>());
    format!(
        "{}.{}.{}",
        info.dwProductVersionMS >> 16,
        info.dwProductVersionMS & 65535,
        info.dwProductVersionLS >> 16
    )
}

fn client(home: &Path, root: &Path) -> Windows {
    Windows {
        home: home.to_owned(),
        root: root.to_owned(),
        events: vec![],
    }
}
fn valid(path: &Path) -> bool {
    path.join("Antigravity.exe").is_file() && path.join("resources/app.asar").is_file()
}

unsafe fn choose(owner: HWND) -> Option<PathBuf> {
    let title = wide(tr(
        "Выберите папку с Antigravity.exe",
        "Select the folder containing Antigravity.exe",
    ));
    let mut name = [0u16; 260];
    let info = BROWSEINFOW {
        hwndOwner: owner,
        pszDisplayName: name.as_mut_ptr(),
        lpszTitle: title.as_ptr(),
        ulFlags: BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE,
        ..Default::default()
    };
    let item = SHBrowseForFolderW(&info);
    if item.is_null() {
        return None;
    }
    let ok = SHGetPathFromIDListW(item, name.as_mut_ptr());
    CoTaskMemFree(item.cast());
    if ok == 0 {
        return None;
    }
    Some(PathBuf::from(String::from_utf16_lossy(
        &name[..name.iter().position(|v| *v == 0)?],
    )))
}

unsafe fn size(win: HWND, dpi: u32) {
    let mut rc = RECT {
        left: 0,
        top: 0,
        right: px(WIDTH, dpi),
        bottom: px(HEIGHT, dpi),
    };
    AdjustWindowRectExForDpi(
        &mut rc,
        GetWindowLongW(win, GWL_STYLE) as u32,
        0,
        GetWindowLongW(win, GWL_EXSTYLE) as u32,
        dpi,
    );
    SetWindowPos(
        win,
        null_mut(),
        0,
        0,
        rc.right - rc.left,
        rc.bottom - rc.top,
        SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE,
    );
    for (id, x, y, w, h) in CONTROLS {
        MoveWindow(
            GetDlgItem(win, id),
            px(x, dpi),
            px(y, dpi),
            px(w, dpi),
            px(h, dpi),
            1,
        );
    }
}

unsafe fn refresh(win: HWND, v: &View) {
    for (id, ..) in CONTROLS {
        let button = GetDlgItem(win, id);
        SetWindowTextW(button, wide(&v.label(id)).as_ptr());
        EnableWindow(
            button,
            (id == TG || id == VPN || (!v.working && (!v.queued || id == PATCH))) as i32,
        );
        InvalidateRect(button, null(), 0);
    }
    InvalidateRect(win, null(), 0);
}

unsafe fn popup(win: HWND, id: i32, dpi: u32) -> Option<u32> {
    let menu = CreatePopupMenu();
    if menu.is_null() {
        return None;
    }
    let values: &[u32] = if id == APP {
        &policy::APP_INTERVALS
    } else {
        &policy::GITHUB_INTERVALS
    };
    for &n in values {
        AppendMenuW(
            menu,
            MF_OWNERDRAW,
            (id as usize * 2048) + n as usize,
            null(),
        );
    }
    let mut rect = RECT::default();
    GetWindowRect(GetDlgItem(win, id), &mut rect);
    let result = TrackPopupMenu(
        menu,
        TPM_RETURNCMD | TPM_RIGHTALIGN | TPM_NONOTIFY,
        rect.right,
        rect.bottom + px(3, dpi),
        0,
        win,
        null(),
    );
    DestroyMenu(menu);
    if result > 0 {
        Some((result % 2048) as u32)
    } else {
        None
    }
}

unsafe extern "system" fn proc(win: HWND, msg: u32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    let ptr = GetWindowLongPtrW(win, GWLP_USERDATA) as *const View;
    if ptr.is_null() {
        return DefWindowProcW(win, msg, wp, lp);
    }
    let view = &*ptr;
    match msg {
        WM_COMMAND if wp >> 16 == 0 => {
            PostMessageW(win, ACTION, wp, 0);
            0
        }
        WM_PAINT => {
            let mut ps = PAINTSTRUCT::default();
            let dc = BeginPaint(win, &mut ps);
            paint::background(dc, view);
            EndPaint(win, &ps);
            0
        }
        WM_ERASEBKGND => 1,
        WM_CTLCOLORBTN => GetStockObject(NULL_BRUSH) as isize,
        WM_DRAWITEM => {
            let item = &*(lp as *const DRAWITEMSTRUCT);
            paint::item(item, view);
            1
        }
        WM_MEASUREITEM => {
            let item = &mut *(lp as *mut MEASUREITEMSTRUCT);
            item.itemWidth = px(96, view.dpi) as u32;
            item.itemHeight = px(32, view.dpi) as u32;
            1
        }
        WM_SETCURSOR if wp as HWND != win && IsWindowEnabled(wp as HWND) != 0 => {
            SetCursor(LoadCursorW(null_mut(), IDC_HAND));
            1
        }
        WM_DPICHANGED => {
            let rect = &*(lp as *const RECT);
            SetWindowPos(
                win,
                null_mut(),
                rect.left,
                rect.top,
                0,
                0,
                SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
            );
            PostMessageW(win, RESCALE, wp & 65535, 0);
            0
        }
        WM_CLOSE if view.working => 0,
        WM_DESTROY => {
            PostQuitMessage(0);
            0
        }
        _ => DefWindowProcW(win, msg, wp, lp),
    }
}

enum Outcome {
    Done(String, bool, Vec<policy::Event>),
    Wait,
}
type WorkResult = io::Result<Outcome>;
enum Job {
    Patch(bool),
    Enable,
    Disable,
    Settings(policy::Intervals),
    Check,
}

fn work(
    job: Job,
    home: &Path,
    root: &Path,
    was_enabled: bool,
    prefs: policy::Intervals,
) -> WorkResult {
    let mut events = vec![];
    match job {
        Job::Check => {
            let (msg, warning) = match native::latest() {
                Some(n) if n > REV => {
                    events.push(policy::Event::Release(n));
                    (
                        format!("{} r{n}", tr("Доступна версия", "Version available")),
                        false,
                    )
                }
                Some(_) => (
                    format!("AutoPatch r{REV} · {}", tr("Обновлений нет", "Up to date")),
                    false,
                ),
                None => (
                    tr("Нет соединения с GitHub", "GitHub unavailable").into(),
                    true,
                ),
            };
            return Ok(Outcome::Done(msg, warning, events));
        }
        Job::Patch(remove) => {
            fs::create_dir_all(home)?;
            let _guard = super::guard(home)?;
            let host = client(home, root);
            let result = if !remove && super::wait::running(root) {
                Attempt::Busy
            } else {
                host.launch_patch(false, remove)?
            };
            match result {
                Attempt::Busy if !remove && !was_enabled && super::wait::running(root) => {
                    return Ok(Outcome::Wait)
                }
                Attempt::Busy => {
                    if !remove && was_enabled {
                        super::wait::queue(&host)?;
                    }
                    return Ok(Outcome::Done(
                        tr(
                            "Выйдите из Antigravity через трей",
                            "Quit Antigravity from the system tray",
                        )
                        .into(),
                        true,
                        events,
                    ));
                }
                Attempt::Incompatible => {
                    return Err(io::Error::other(tr(
                        "Сборка несовместима. Подробности в last.log",
                        "Incompatible build. See last.log",
                    )))
                }
                Attempt::Retry => {
                    return Err(io::Error::other(tr(
                        "Ошибка установки. Подробности в last.log",
                        "Patch operation failed. See last.log",
                    )))
                }
                Attempt::Installed => {}
            }
        }
        Job::Enable => {
            enable(home, root.to_owned(), prefs)?;
            events = super::run_once(home)?;
            let mut status = String::new();
            let mut warning = false;
            events.retain(|event| match event {
                policy::Event::Installed => false,
                policy::Event::CloseClient => {
                    status = tr(
                        "Выйдите из Antigravity через трей",
                        "Quit Antigravity from the system tray",
                    )
                    .into();
                    warning = true;
                    false
                }
                _ => true,
            });
            return Ok(Outcome::Done(status, warning, events));
        }
        Job::Disable => disable(home)?,
        Job::Settings(next) => configure(home, root, next, was_enabled)?,
    }
    Ok(Outcome::Done(String::new(), false, events))
}

pub fn open(home: PathBuf, mut root: PathBuf, request_enable: bool) -> io::Result<()> {
    unsafe {
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
        let com = CoInitializeEx(null_mut(), COINIT_APARTMENTTHREADED as u32);
        let mut token = 0usize;
        let input = GdiplusStartupInput {
            GdiplusVersion: 1,
            ..Default::default()
        };
        if GdiplusStartup(&mut token, &input, null_mut()) != 0 {
            return Err(io::Error::other("GDI+"));
        }
        let instance = GetModuleHandleW(null());
        let class = w!("Skvoza.AutoPatch.Panel");
        let wc = WNDCLASSW {
            lpfnWndProc: Some(proc),
            hInstance: instance,
            lpszClassName: class,
            hCursor: LoadCursorW(null_mut(), IDC_ARROW),
            ..Default::default()
        };
        if RegisterClassW(&wc) == 0 {
            return Err(io::Error::last_os_error());
        }
        let win = CreateWindowExW(
            WS_EX_DLGMODALFRAME,
            class,
            wide(&format!("SKVOZA AutoPatch   ·   r{REV}")).as_ptr(),
            WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN,
            CW_USEDEFAULT,
            CW_USEDEFAULT,
            400,
            400,
            null_mut(),
            null_mut(),
            instance,
            null(),
        );
        if win.is_null() {
            return Err(io::Error::last_os_error());
        }
        let dark = 1i32;
        DwmSetWindowAttribute(
            win,
            DWMWA_USE_IMMERSIVE_DARK_MODE as u32,
            (&dark as *const i32).cast(),
            4,
        );
        let bar = 0x00171514u32;
        DwmSetWindowAttribute(
            win,
            DWMWA_CAPTION_COLOR as u32,
            (&bar as *const u32).cast(),
            4,
        );
        let mut v = Box::new(View {
            dpi: GetDpiForWindow(win),
            installed: false,
            enabled: false,
            prefs: intervals(&home),
            version: String::new(),
            valid: false,
            working: false,
            message: String::new(),
            warning: false,
            hot: 0,
            legacy: false,
            queued: false,
        });
        let reload = |v: &mut View, root: &Path| {
            v.valid = valid(root);
            v.version = version(root);
            v.installed = client(&home, root).has_patch();
            v.enabled = active(&home);
            v.legacy = v.enabled
                && fs::read_to_string(home.join("revision.txt")).unwrap_or_default()
                    != REV.to_string();
            v.prefs = intervals(&home);
        };
        reload(&mut v, &root);
        SetWindowLongPtrW(win, GWLP_USERDATA, &*v as *const View as isize);
        for (id, ..) in CONTROLS {
            let child = CreateWindowExW(
                0,
                w!("BUTTON"),
                null(),
                WS_VISIBLE | WS_CHILD | WS_TABSTOP | BS_OWNERDRAW as u32,
                0,
                0,
                1,
                1,
                win,
                id as usize as HMENU,
                instance,
                null(),
            );
            if child.is_null() {
                return Err(io::Error::last_os_error());
            }
        }
        size(win, v.dpi);
        let mut workarea = RECT::default();
        SystemParametersInfoW(SPI_GETWORKAREA, 0, (&mut workarea as *mut RECT).cast(), 0);
        let mut bounds = RECT::default();
        GetWindowRect(win, &mut bounds);
        SetWindowPos(
            win,
            null_mut(),
            (workarea.left + workarea.right - bounds.right + bounds.left) / 2,
            (workarea.top + workarea.bottom - bounds.bottom + bounds.top) / 2,
            0,
            0,
            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        );
        refresh(win, &v);
        ShowWindow(win, SW_SHOWDEFAULT);
        UpdateWindow(win);
        let mut pending: Option<thread::JoinHandle<WorkResult>> = None;
        if request_enable
            && !v.enabled
            && MessageBoxW(
                win,
                wide(&format!(
                    "{}\n\n{}",
                    tr("Включить автопатчер?", "Enable AutoPatch?"),
                    root.display()
                ))
                .as_ptr(),
                w!("SKVOZA AutoPatch"),
                MB_YESNO | MB_ICONQUESTION,
            ) == IDYES
        {
            PostMessageW(win, ACTION, AUTO as usize, 0);
        }
        let mut stamp = client(&home, &root).fingerprint();
        // Keep the open panel in sync when a scheduled or manual patch finishes elsewhere.
        SetTimer(win, 1, 1000, None);
        let mut msg = MSG::default();
        while GetMessageW(&mut msg, null_mut(), 0, 0) > 0 {
            if msg.hwnd == win && msg.message == WM_TIMER && !v.working {
                let fresh = client(&home, &root).fingerprint();
                if fresh != stamp {
                    v.queued = false;
                    reload(&mut v, &root);
                    v.message.clear();
                    v.warning = false;
                    stamp = fresh;
                    refresh(win, &v);
                } else if v.queued && !super::wait::running(&root) {
                    v.queued = false;
                    PostMessageW(win, ACTION, PATCH as usize, 0);
                }
                continue;
            }
            if msg.message == WM_MOUSEMOVE || msg.message == 0x02a3 {
                // WM_MOUSELEAVE
                let id = GetDlgCtrlID(msg.hwnd);
                let new = if msg.message == WM_MOUSEMOVE && (PATCH..=CHECK).contains(&id) {
                    id
                } else {
                    0
                };
                if new != v.hot && (msg.message == WM_MOUSEMOVE || id == v.hot) {
                    let old = v.hot;
                    v.hot = new;
                    if new != 0 {
                        let mut track = TRACKMOUSEEVENT {
                            cbSize: std::mem::size_of::<TRACKMOUSEEVENT>() as u32,
                            dwFlags: TME_LEAVE,
                            hwndTrack: msg.hwnd,
                            dwHoverTime: 0,
                        };
                        TrackMouseEvent(&mut track);
                    }
                    for k in [old, new] {
                        if k > 0 {
                            InvalidateRect(GetDlgItem(win, k), null(), 0);
                        }
                    }
                }
            }
            if msg.hwnd == win && msg.message == RESCALE {
                v.dpi = msg.wParam as u32;
                size(win, v.dpi);
                refresh(win, &v);
                continue;
            }
            if msg.hwnd == win && msg.message == DONE {
                if let Some(job) = pending.take() {
                    v.working = false;
                    reload(&mut v, &root);
                    stamp = client(&home, &root).fingerprint();
                    match job
                        .join()
                        .unwrap_or_else(|_| Err(io::Error::other("AutoPatch")))
                    {
                        Ok(Outcome::Wait) => {
                            v.queued = true;
                            v.message = tr(
                                "Выйдите из Antigravity через трей",
                                "Quit Antigravity from the tray",
                            )
                            .into();
                            v.warning = true;
                        }
                        Ok(Outcome::Done(status, warning, events)) => {
                            v.message = status;
                            v.warning = warning;
                            show(events, &home);
                        }
                        Err(e) => {
                            v.message = tr("Не удалось выполнить действие", "Action failed").into();
                            v.warning = true;
                            MessageBoxW(
                                win,
                                wide(&format!("{e}\n\n{}", home.display())).as_ptr(),
                                w!("SKVOZA AutoPatch"),
                                MB_ICONWARNING,
                            );
                        }
                    }
                    refresh(win, &v);
                }
                continue;
            }
            if msg.hwnd == win && msg.message == ACTION {
                let id = msg.wParam as i32;
                if id == TG {
                    native::open_link("https://t.me/cors_ai");
                    continue;
                }
                if id == VPN {
                    native::open_link("https://skvoza.online/");
                    continue;
                }
                if v.working {
                    continue;
                }
                if v.queued {
                    if id == PATCH {
                        v.queued = false;
                        v.warning = false;
                        v.message.clear();
                        refresh(win, &v);
                    }
                    continue;
                }
                if id == FOLDER || (id == PATCH && !v.valid) {
                    if v.enabled {
                        MessageBoxW(
                            win,
                            wide(tr(
                                "Для смены папки отключите автопатчер.",
                                "Turn off AutoPatch to change the folder.",
                            ))
                            .as_ptr(),
                            w!("AutoPatch"),
                            MB_ICONINFORMATION,
                        );
                        continue;
                    }
                    if let Some(dir) = choose(win) {
                        if valid(&dir) {
                            root = dir;
                            v.message.clear();
                            v.warning = false;
                            reload(&mut v, &root);
                            stamp = client(&home, &root).fingerprint();
                        } else {
                            v.message = tr(
                                "Выберите папку с Antigravity.exe",
                                "Select the folder with Antigravity.exe",
                            )
                            .into();
                            v.warning = true;
                        }
                        refresh(win, &v);
                    }
                    continue;
                }
                let job = match id {
                    PATCH => {
                        if v.installed {
                            let confirm=tr("Снять патч и восстановить исходное приложение? Автопатчер будет приостановлен. Чаты и настройки сохранятся.",
                                "Remove the patch and restore the original app? AutoPatch will pause. Your chats and settings will be kept.");
                            if MessageBoxW(
                                win,
                                wide(confirm).as_ptr(),
                                wide(tr("Снять патч?", "Remove patch?")).as_ptr(),
                                MB_YESNO | MB_DEFBUTTON2 | MB_ICONQUESTION,
                            ) != IDYES
                            {
                                continue;
                            }
                        }
                        Job::Patch(v.installed)
                    }
                    AUTO if v.enabled => Job::Disable,
                    AUTO if v.valid => Job::Enable,
                    CHECK if v.legacy => Job::Enable,
                    CHECK => Job::Check,
                    AUTO => {
                        PostMessageW(win, ACTION, FOLDER as usize, 0);
                        continue;
                    }
                    APP | GITHUB => {
                        let Some(n) = popup(win, id, v.dpi) else {
                            continue;
                        };
                        let mut prefs = v.prefs;
                        if id == APP {
                            prefs.app_minutes = n;
                        } else {
                            prefs.github_minutes = n;
                        }
                        if prefs == v.prefs && !v.legacy {
                            continue;
                        }
                        Job::Settings(prefs)
                    }
                    _ => continue,
                };
                v.message = match job {
                    Job::Patch(true) => tr("Восстановление оригинала…", "Restoring original…"),
                    Job::Patch(false) => tr("Установка патча…", "Applying patch…"),
                    Job::Enable => tr("Включение автопатчера…", "Enabling AutoPatch…"),
                    Job::Check => tr("Проверка GitHub…", "Checking GitHub…"),
                    _ => tr("Сохранение настроек…", "Saving settings…"),
                }
                .into();
                v.working = true;
                v.warning = false;
                refresh(win, &v);
                let (h, r, on, prefs, window) =
                    (home.clone(), root.clone(), v.enabled, v.prefs, win as usize);
                pending = Some(thread::spawn(move || {
                    let result = work(job, &h, &r, on, prefs);
                    PostMessageW(window as HWND, DONE, 0, 0);
                    result
                }));
                continue;
            }
            if msg.message == WM_KEYDOWN && msg.wParam == VK_ESCAPE as usize {
                PostMessageW(win, WM_CLOSE, 0, 0);
                continue;
            }
            if msg.message == WM_KEYDOWN && msg.wParam == VK_RETURN as usize && msg.hwnd != win {
                SendMessageW(msg.hwnd, BM_CLICK, 0, 0);
                continue;
            }
            if IsDialogMessageW(win, &msg) == 0 {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
        }
        GdiplusShutdown(token);
        if com >= 0 {
            CoUninitialize();
        }
        Ok(())
    }
}
