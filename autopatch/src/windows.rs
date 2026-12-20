#![cfg_attr(not(test), windows_subsystem = "windows")]
mod native;
mod policy {
    include!(concat!(env!("OUT_DIR"), "/policy.rs"));
}
mod paint;
mod panel;
mod wait;
use native::{dialog, language as tr};
use policy::{Attempt, Event, Host, State};
use std::fs::{self, OpenOptions};
use std::io::{self, Error, ErrorKind};
use std::os::windows::{
    fs::{MetadataExt, OpenOptionsExt},
    process::CommandExt,
};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

const REV: u32 = include!(concat!(env!("OUT_DIR"), "/revision.in"));
const WORKERS: [[u8; 32]; 2] = include!(concat!(env!("OUT_DIR"), "/workers.in"));
const NO_WINDOW: u32 = 0x08000000;
fn local_dir() -> io::Result<PathBuf> {
    let base = std::env::var_os("LOCALAPPDATA").ok_or_else(|| Error::other("LOCALAPPDATA"))?;
    Ok(PathBuf::from(base))
}
fn system(name: &str) -> Command {
    let dir = PathBuf::from(std::env::var_os("SystemRoot").unwrap()).join("System32");
    let mut cmd = Command::new(dir.join(name));
    cmd.creation_flags(NO_WINDOW);
    cmd
}

fn read_worker(file: &Path) -> io::Result<Vec<u8>> {
    if fs::metadata(file)?.len() > 16 * 1024 * 1024 {
        return Err(Error::other("Invalid patch executable size"));
    }
    let data = fs::read(file)?;
    if !native::hash(&data).is_some_and(|digest| WORKERS.contains(&digest)) {
        return Err(Error::other(
            "Patch executable does not belong to this release. Extract the full ZIP again.",
        ));
    }
    Ok(data)
}

fn write_file(path: &Path, data: &[u8]) -> io::Result<()> {
    let tmp = path.with_extension("tmp");
    fs::write(&tmp, data)?;
    fs::rename(tmp, path)
}

fn task_name(home: &Path) -> String {
    let digest = native::hash(home.to_string_lossy().as_bytes()).unwrap();
    format!(
        "SKVOZA Antigravity AutoPatch {:02x}{:02x}{:02x}{:02x}",
        digest[0], digest[1], digest[2], digest[3]
    )
}

fn schedule(home: &Path, enable: bool, minutes: u32) -> io::Result<()> {
    let name = task_name(home);
    let mut command = system("schtasks.exe");
    let task = home.join("task.xml");
    if enable {
        // schtasks' /SC MINUTE default disables the task on battery.
        let exe = home
            .join("AutoPatch.exe")
            .display()
            .to_string()
            .replace('&', "&amp;")
            .replace('<', "&lt;")
            .replace('>', "&gt;");
        let xml = include_str!("task.xml")
            .replace("{minutes}", &minutes.to_string())
            .replace("{exe}", &exe);
        let bytes: Vec<u8> = std::iter::once(0xfeffu16)
            .chain(xml.encode_utf16())
            .flat_map(u16::to_le_bytes)
            .collect();
        write_file(&task, &bytes)?;
        command
            .args(["/Create", "/TN", &name, "/XML"])
            .arg(&task)
            .arg("/F");
    } else {
        command.args(["/Delete", "/TN", &name, "/F"]);
    }
    let result = command.output();
    if enable {
        let _ = fs::remove_file(task);
    }
    let out = result?;
    if !out.status.success() {
        return Err(Error::other(format!(
            "Task Scheduler ({name}): {}",
            String::from_utf8_lossy(&out.stderr)
        )));
    }
    Ok(())
}

fn intervals(home: &Path) -> policy::Intervals {
    let source = fs::read_to_string(home.join("intervals.txt")).unwrap_or_default();
    // Only migrate the old default pair. An explicit r10 selection of the
    // same periods is stored as "10 1440m" and will always round-trip.
    if source.trim() == "10 24" {
        return policy::defaults();
    }
    let mut values = source.split_whitespace();
    let app = values.next().and_then(|v| v.parse().ok()).unwrap_or(0);
    let github = values.next().unwrap_or_default();
    // r9 stored a bare hour count. Use an explicit unit for sub-hour values.
    let minutes = match github.strip_suffix('m') {
        Some(n) => n.parse().unwrap_or(0),
        None => github.parse::<u32>().unwrap_or(0).saturating_mul(60),
    };
    policy::validated(app, minutes)
}

fn save_intervals(home: &Path, value: policy::Intervals) -> io::Result<()> {
    write_file(
        &home.join("intervals.txt"),
        format!("{} {}m\n", value.app_minutes, value.github_minutes).as_bytes(),
    )
}

fn active(home: &Path) -> bool {
    home.join("target.txt").is_file()
        && !home.join("paused").exists()
        && system("schtasks.exe")
            .args(["/Query", "/TN", &task_name(home)])
            .output()
            .is_ok_and(|o| o.status.success())
}

fn worker_path(home: &Path) -> io::Result<PathBuf> {
    let exe = std::env::current_exe()?;
    if exe.parent() == Some(home) {
        return Ok(home.join("patch.exe"));
    }
    let arm = std::env::var("PROCESSOR_ARCHITECTURE").as_deref() == Ok("ARM64")
        || std::env::var("PROCESSOR_ARCHITEW6432").as_deref() == Ok("ARM64");
    let worker = if arm {
        "patch-arm64.exe"
    } else {
        "patch-amd64.exe"
    };
    let file = exe.parent().unwrap().join("bin").join(worker);
    if !file.is_file() {
        return Err(io::Error::other(tr(
            "Распакуйте архив целиком. Рядом с AutoPatch.exe должна быть папка bin.",
            "Extract the whole ZIP. Keep the bin folder next to AutoPatch.exe.",
        )));
    }
    Ok(file)
}

fn configure(home: &Path, root: &Path, prefs: policy::Intervals, enabled: bool) -> io::Result<()> {
    if enabled
        && fs::read_to_string(home.join("revision.txt")).unwrap_or_default() != REV.to_string()
    {
        return enable(home, root.to_owned(), prefs);
    }
    fs::create_dir_all(home)?;
    let _guard = guard(home)?;
    let previous = intervals(home);
    let reschedule = enabled && policy::cadence(previous) != policy::cadence(prefs);
    if enabled && previous != prefs {
        let path = home.join("state.txt");
        let mut state = read_state(&path);
        if previous.github_minutes != prefs.github_minutes {
            state.check_at = 0;
        }
        if previous.app_minutes != prefs.app_minutes {
            state.app_at = 0;
        }
        save_state(&path, &state)?;
    }
    if reschedule {
        schedule(home, true, policy::cadence(prefs))?;
    }
    if let Err(e) = save_intervals(home, prefs) {
        if reschedule {
            let _ = schedule(home, true, policy::cadence(previous));
        }
        return Err(e);
    }
    Ok(())
}

fn enable(home: &Path, requested: PathBuf, prefs: policy::Intervals) -> io::Result<()> {
    let full = requested.canonicalize()?;
    let target = full.to_str().ok_or_else(|| Error::other("Invalid path"))?;
    let target = target.strip_prefix(r"\\?\").unwrap_or(target);
    let root = Path::new(target);
    if !root.is_absolute()
        || !root.join("Antigravity.exe").is_file()
        || !root.join("resources/app.asar").is_file()
    {
        return Err(Error::other("Select the Antigravity Desktop directory containing Antigravity.exe and resources/app.asar."));
    }
    let exe = std::env::current_exe()?;
    let helper = read_worker(&worker_path(home)?)?;
    fs::create_dir_all(home)?;
    let _guard = guard(home)?;
    fs::write(home.join("paused"), b"Configuring")?;
    wait::cancel(home);
    if exe.parent() != Some(home) {
        let host = home.join("AutoPatch.exe");
        let bytes = fs::read(&exe)?;
        if fs::read(&host).ok().as_ref() != Some(&bytes) {
            write_file(&host, &bytes)?;
        }
        write_file(&home.join("patch.exe"), &helper)?;
    }
    write_file(&home.join("target.txt"), target.as_bytes())?;
    write_file(&home.join("state.txt"), b"")?;
    save_intervals(home, prefs)?;
    write_file(&home.join("revision.txt"), REV.to_string().as_bytes())?;
    schedule(home, true, policy::cadence(prefs))?;
    fs::remove_file(home.join("paused"))?;
    Ok(())
}

fn disable(home: &Path) -> io::Result<()> {
    if !home.join("target.txt").is_file() {
        return Ok(());
    }
    let lock = guard(home)?;
    fs::write(home.join("paused"), b"Disabled")?;
    schedule(home, false, 0)?;
    wait::cancel(home);
    let inside = std::env::current_exe()?.parent() == Some(home);
    for f in [
        "patch.exe",
        "AutoPatch.exe",
        "state.txt",
        "revision.txt",
        "last.log",
        "target.txt",
        "wait.lock",
    ] {
        if inside && (f == "patch.exe" || f == "AutoPatch.exe") {
            continue;
        }
        let path = home.join(f);
        if path.try_exists()? {
            if let Err(e) = fs::remove_file(path) {
                // A notification or another open panel can still own the
                // executable. The schedule and its target are already disabled.
                if f != "AutoPatch.exe" || !matches!(e.raw_os_error(), Some(5 | 32)) {
                    return Err(e);
                }
            }
        }
    }
    fs::remove_file(home.join("paused"))?;
    drop(lock);
    let _ = fs::remove_file(home.join("lock"));
    let _ = fs::remove_dir(home); // Keep interval preferences if present.
    Ok(())
}

fn guard(home: &Path) -> io::Result<fs::File> {
    exclusive(home, "lock")
}

fn exclusive(home: &Path, name: &str) -> io::Result<fs::File> {
    OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .share_mode(0)
        .open(home.join(name))
}

struct Windows {
    root: PathBuf,
    home: PathBuf,
    events: Vec<Event>,
}
impl Windows {
    fn launch_patch(&self, auto: bool, remove: bool) -> io::Result<Attempt> {
        let worker = if auto {
            self.home.join("patch.exe")
        } else {
            worker_path(&self.home)?
        };
        // Deny writes and replacement between verification and process startup.
        let _lock = OpenOptions::new().read(true).share_mode(1).open(&worker)?;
        read_worker(&worker)?;
        let mut cmd = Command::new(&worker);
        cmd.arg(if remove { "uninstall" } else { "install" });
        if auto {
            cmd.arg("--automatic");
        }
        let out = cmd
            .arg("--app")
            .arg(&self.root)
            .creation_flags(NO_WINDOW)
            .output()?;
        let _ = fs::write(
            self.home.join("last.log"),
            [out.stdout, out.stderr].concat(),
        );
        Ok(match out.status.code() {
            Some(0) if self.has_patch() != remove => Attempt::Installed,
            Some(3) => Attempt::Busy,
            Some(4) => Attempt::Incompatible,
            _ => Attempt::Retry,
        })
    }
}
impl Host for Windows {
    fn fingerprint(&self) -> u64 {
        // Only file metadata is touched on the fast path.
        let mut stamp = 0u64;
        for path in [
            "resources/app.asar",
            "resources/bin/language_server.exe",
            "Antigravity.exe",
        ] {
            let Ok(meta) = fs::metadata(self.root.join(path)) else {
                return 0;
            };
            if !meta.is_file() || meta.file_size() == 0 {
                return 0;
            }
            stamp =
                stamp.rotate_left(21) ^ meta.last_write_time() ^ meta.file_size().rotate_left(7);
        }
        stamp ^ self.root.join("resources/local-ui/main.js").is_file() as u64
    }
    fn has_patch(&self) -> bool {
        if !self.root.join("resources/local-ui/main.js").is_file() {
            return false;
        }
        // An updater can leave a stale UI directory behind. Check the packed
        // modules as well, once per changed fingerprint.
        use std::io::Read;
        let Ok(mut file) = fs::File::open(self.root.join("resources/app.asar")) else {
            return false;
        };
        let mut prefix = [0; 16];
        if file.read_exact(&mut prefix).is_err() {
            return false;
        }
        let size = u32::from_le_bytes(prefix[12..16].try_into().unwrap()) as usize;
        if size > 16 * 1024 * 1024 {
            return false;
        }
        let mut header = vec![0; size];
        if file.read_exact(&mut header).is_err() {
            return false;
        }
        let Ok(json) = std::str::from_utf8(&header) else {
            return false;
        };
        json.contains("\"preview.cjs\"") && json.contains("\"dimensions.cjs\"")
    }
    fn install(&mut self) -> Attempt {
        self.launch_patch(true, false).unwrap_or_else(|e| {
            let _ = fs::write(self.home.join("last.log"), e.to_string());
            Attempt::Retry
        })
    }
    fn latest(&mut self) -> Option<u32> {
        native::latest()
    }
    fn notify(&mut self, message: Event) {
        self.events.push(message);
    }
}

fn read_state(path: &Path) -> State {
    let Ok(data) = fs::read_to_string(path) else {
        return policy::initial();
    };
    let mut items = data
        .split_whitespace()
        .map(|s| s.parse::<u64>().unwrap_or(0));
    let mut next = || items.next().unwrap_or(0);
    State {
        done: next(),
        waiting: next(),
        failed: next(),
        retry_at: next(),
        check_at: next(),
        notified: next() as u32,
        app_at: next(),
    }
}

fn run_once(home: &Path) -> io::Result<Vec<Event>> {
    let lock = guard(home)?;
    if home.join("paused").try_exists()? {
        return Ok(vec![]);
    }
    let root = PathBuf::from(fs::read_to_string(home.join("target.txt"))?);
    let path = home.join("state.txt");
    let mut host = Windows {
        home: home.to_owned(),
        root,
        events: vec![],
    };
    let mut state = read_state(&path);
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs();
    let prefs = intervals(home);
    let watching = state.waiting != 0 && wait::active(home);
    if !watching {
        policy::check_app(&mut host, &mut state, now, prefs);
    }
    save_state(&path, &state)?;
    if !watching && state.waiting != 0 && !cfg!(test) {
        // A failed launch is recoverable. The next trigger retries normally.
        let _ = wait::start(state.waiting);
    }
    // Network timeouts must never lock out a local install or the settings panel.
    drop(lock);
    let previous = (state.check_at, state.notified);
    policy::check_release(&mut host, &mut state, now, REV, prefs);
    if (state.check_at, state.notified) != previous {
        let saved = (|| -> io::Result<bool> {
            let _lock = guard(home)?;
            if home.join("paused").try_exists()?
                || intervals(home) != prefs
                || Path::new(&fs::read_to_string(home.join("target.txt"))?) != host.root
            {
                return Ok(false);
            }
            let mut current = read_state(&path);
            if (current.check_at, current.notified) != previous {
                return Ok(false);
            }
            current.check_at = state.check_at;
            current.notified = state.notified;
            save_state(&path, &current)?;
            Ok(true)
        })();
        if !matches!(saved, Ok(true)) {
            host.events.retain(|e| !matches!(e, Event::Release(_)));
        }
    }
    if state.waiting != 0 && read_state(&path).waiting != state.waiting {
        host.events.retain(|e| !matches!(e, Event::CloseClient));
    }
    Ok(host.events)
}

fn save_state(path: &Path, state: &State) -> io::Result<()> {
    let text = format!(
        "{} {} {} {} {} {} {}\n",
        state.done,
        state.waiting,
        state.failed,
        state.retry_at,
        state.check_at,
        state.notified,
        state.app_at
    );
    if fs::read(path).unwrap_or_default() != text.as_bytes() {
        write_file(path, text.as_bytes())?;
    }
    Ok(())
}

fn show(events: Vec<Event>, home: &Path) {
    if events.is_empty() {
        return;
    }
    let pending = matches!(&events[..], [Event::CloseClient]);
    let mut msg = String::new();
    let mut release = false;
    for event in events {
        let text=match event {
            Event::Installed=>tr("Патч установлен. Можно открыть Antigravity.","Patch applied. You can open Antigravity."),
            Event::CloseClient=>tr("Сохраните работу и выйдите из Antigravity через трей. После выхода патч установится автоматически.","Save your work and quit Antigravity from the system tray. AutoPatch will apply the patch after exit."),
            Event::Incompatible=>tr("Этот клиент требует проверки совместимости. Запустите Check.cmd из архива патча.","This client needs a compatibility check. Run Check.cmd from the patch archive."),
            Event::Failed=>tr("Установить патч не удалось. Автопатчер повторит попытку.","Installation failed. AutoPatch will retry."),
            Event::Release(n)=>{
                release=true;
                msg.push_str(&format!("\n{} r{n}. ",tr("Вышла версия","New release")));
                tr("Открыть GitHub?","Open GitHub?")
            }
        };
        msg.push_str(text);
        msg.push('\n');
        if matches!(event, Event::Failed | Event::Incompatible) {
            msg.push_str(&home.join("last.log").display().to_string());
            msg.push('\n');
        }
    }
    if pending {
        wait::prompt(&msg);
    } else if dialog(&msg, if release { 0x44 } else { 0x40 }) == 6 && release {
        native::open_link(native::LATEST);
    }
}

fn action(args: &[std::ffi::OsString]) -> io::Result<()> {
    let local = local_dir()?;
    let home = local.join("AntiGravity-SKVOZA-UI/Auto");
    let mode = args.first().and_then(|s| s.to_str()).unwrap_or("");
    match mode {
        "--wait" => {
            if let Some(stamp) = args.get(1).and_then(|s| s.to_str()?.parse().ok()) {
                show(wait::after_exit(&home, stamp)?, &home);
            }
        }
        "--tick" => {
            // A stale task from another user profile must never act on this one.
            if std::env::current_exe()?.parent() != Some(home.as_path()) {
                return Err(io::Error::other("Unexpected scheduler location"));
            }
            show(run_once(&home)?, &home)
        }
        "--disable" => {
            disable(&home)?;
            dialog(
                tr(
                    "Автопатчер отключён. Для удаления самого патча запустите Uninstall.cmd.",
                    "AutoPatch disabled. Use Uninstall.cmd to remove the patch itself.",
                ),
                0x40,
            );
        }
        "" | "--enable" | "--app" => {
            let target = args
                .get(1)
                .map(PathBuf::from)
                .or_else(|| {
                    fs::read_to_string(home.join("target.txt"))
                        .ok()
                        .map(PathBuf::from)
                })
                .unwrap_or_else(|| local.join("Programs/antigravity"));
            panel::open(home, target, mode == "--enable")?;
        }
        _ => {
            return Err(Error::new(
                ErrorKind::InvalidInput,
                "AutoPatch.exe [--enable [path] | --disable]",
            ))
        }
    }
    Ok(())
}
fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if let Err(e) = action(&args) {
        if args.first().is_none_or(|v| v != "--tick" && v != "--wait") {
            dialog(&e.to_string(), 0x10);
        }
        std::process::exit(1);
    }
}
#[cfg(test)]
mod tests;
