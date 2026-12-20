use super::*;
struct Mock {
    stamp: u64,
    patched: bool,
    running: bool,
    bad: bool,
    fail: bool,
    calls: u32,
    checks: u32,
    notices: Vec<Event>,
    remote: Option<u32>,
}
fn mock() -> Mock {
    Mock {
        stamp: 1,
        patched: false,
        running: false,
        bad: false,
        fail: false,
        calls: 0,
        checks: 0,
        notices: vec![],
        remote: Some(REV),
    }
}
impl Host for Mock {
    fn fingerprint(&self) -> u64 {
        self.stamp
    }
    fn has_patch(&self) -> bool {
        self.patched
    }
    fn install(&mut self) -> Attempt {
        self.calls += 1;
        if self.running {
            return Attempt::Busy;
        }
        if self.bad {
            return Attempt::Incompatible;
        }
        if self.fail {
            return Attempt::Retry;
        }
        self.patched = true;
        self.stamp += 1;
        Attempt::Installed
    }
    fn latest(&mut self) -> Option<u32> {
        self.checks += 1;
        self.remote
    }
    fn notify(&mut self, event: Event) {
        self.notices.push(event);
    }
}
#[test]
fn wait_then_patch_once_per_build() {
    let mut m = mock();
    let mut s = policy::initial();
    m.running = true;
    for now in [0, 600, 1200] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert!(matches!(&m.notices[..], [Event::CloseClient]));
    m.running = false;
    for now in [1800, 2400, 3000] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert!(m.patched);
    assert_eq!(m.calls, 4);
    assert_eq!(m.checks, 4);
    m.stamp += 1;
    m.patched = false;
    policy::tick(&mut m, &mut s, 3600, REV, policy::defaults());
    assert_eq!(m.calls, 5);
    assert!(matches!(
        &m.notices[..],
        [Event::CloseClient, Event::Installed, Event::Installed]
    ));
}
#[test]
fn incompatible_waits_for_change() {
    let mut m = mock();
    m.bad = true;
    let mut s = policy::initial();
    for now in [0, 600, 1200, 86400] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert_eq!(m.calls, 1);
    assert!(matches!(&m.notices[..], [Event::Incompatible]));
    m.stamp += 1;
    m.bad = false;
    policy::tick(&mut m, &mut s, 87000, REV, policy::defaults());
    assert!(m.patched);
}
#[test]
fn no_network_still_patches_and_recovers() {
    let mut m = mock();
    let mut s = policy::initial();
    m.remote = None;
    policy::tick(&mut m, &mut s, 0, REV, policy::defaults());
    assert!(m.patched);
    m.remote = Some(REV + 1);
    for now in [600, 1200, 3600, 3700, 90000] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert_eq!(m.checks, 5);
    assert!(matches!(
        &m.notices[..],
        [Event::Installed, Event::Release(_)]
    ));
    m.remote = Some(REV + 2);
    policy::tick(&mut m, &mut s, 176400, REV, policy::defaults());
    assert_eq!(m.notices.len(), 3);
}
#[test]
fn retry_and_no_popup_loop() {
    let mut m = mock();
    let mut s = policy::initial();
    m.fail = true;
    for now in [0, 600, 1200, 3600] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert_eq!(m.calls, 4);
    assert!(matches!(&m.notices[..], [Event::Failed]));
    m.fail = false;
    policy::tick(&mut m, &mut s, 7200, REV, policy::defaults());
    assert!(m.patched);
}
#[test]
fn redirect_must_be_a_release() {
    let url = "https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/tag/";
    for (tag, expected) in [
        ("r9", Some(9)),
        ("v2.40.0-r6", Some(6)),
        ("r100", Some(100)),
        ("r", None),
        ("r99?thing", None),
        ("r999999999999999999", None),
    ] {
        assert_eq!(policy::revision(&format!("{url}{tag}")), expected);
    }
    assert_eq!(policy::revision("https://example.com/r800"), None);
    assert!(native::hash(b"test").is_some());
}
#[test]
#[ignore]
fn live_github() {
    let tag = native::latest().expect("expected a GitHub redirect");
    println!("Github r{tag}");
    assert!(tag > 0);
}

#[test]
#[ignore]
fn isolated_tick() {
    let Some(test_root) = std::env::var_os("SKVOZA_TEST_HOME") else {
        return;
    };
    assert_eq!(local_dir().unwrap(), PathBuf::from(test_root));
    let home = local_dir().unwrap().join("AntiGravity-SKVOZA-UI/Auto");
    let events = if std::env::var_os("SKVOZA_WAIT_EXIT").is_some() {
        let stamp = read_state(&home.join("state.txt")).waiting;
        assert_ne!(stamp, 0);
        wait::after_exit(&home, stamp).unwrap()
    } else {
        run_once(&home).unwrap()
    };
    let result = match &events[..] {
        [] => "idle",
        [Event::Installed] => "installed",
        [Event::CloseClient] => "waiting",
        [Event::Incompatible] => "incompatible",
        [Event::Failed] => "failed",
        _ => "unexpected",
    };
    assert_eq!(result, std::env::var("SKVOZA_EXPECT").unwrap());
}

#[test]
#[ignore]
fn temporary_schedule() {
    let home = std::env::temp_dir().join(format!("AutoPatch test & {}", std::process::id()));
    fs::create_dir(&home).unwrap();
    // No target or executable is placed here. A trigger cannot patch anything.
    schedule(&home, true, policy::cadence(policy::defaults())).unwrap();
    let result = system("schtasks.exe")
        .args(["/Query", "/TN", &task_name(&home), "/XML"])
        .output();
    schedule(&home, false, 0).unwrap();
    fs::remove_dir(&home).unwrap();
    let xml = String::from_utf8_lossy(&result.unwrap().stdout).replace('\0', "");
    for want in [
        "<Interval>PT1M</Interval>",
        "<MultipleInstancesPolicy>Parallel</MultipleInstancesPolicy>",
        "InteractiveToken",
        "<DisallowStartIfOnBatteries>false",
        "AutoPatch.exe",
        "--tick",
    ] {
        assert!(xml.contains(want), "missing {want}");
    }
}

#[test]
fn configurable_intervals_and_bad_values() {
    let custom = policy::validated(15, 180);
    let mut host = mock();
    let mut state = policy::initial();
    for now in [0, 900, 10799, 10800] {
        policy::tick(&mut host, &mut state, now, REV, custom);
    }
    assert_eq!(host.checks, 2);
    assert_eq!(state.check_at, 21600);
    assert!(policy::validated(0, 0) == policy::defaults());
    let home = std::env::temp_dir().join(format!("AutoPatch intervals {}", std::process::id()));
    fs::create_dir(&home).unwrap();
    fs::write(home.join("intervals.txt"), "10 24\n").unwrap();
    assert!(intervals(&home) == policy::defaults());
    save_intervals(&home, policy::validated(10, 1440)).unwrap();
    assert!(intervals(&home) == policy::validated(10, 1440));
    fs::write(home.join("intervals.txt"), "15 3\n").unwrap();
    assert!(intervals(&home) == custom);
    configure(&home, &home, custom, false).unwrap();
    assert!(intervals(&home) == custom);
    assert!(!home.join("target.txt").exists());
    fs::remove_file(home.join("intervals.txt")).unwrap();
    fs::remove_file(home.join("lock")).unwrap();
    fs::remove_dir(home).unwrap();
}

#[test]
fn independent_schedules_recover_from_jitter_and_offline() {
    let prefs = policy::validated(60, 5);
    assert_eq!(policy::cadence(prefs), 5);
    assert_eq!(policy::cadence(policy::validated(2, 15)), 1);
    let mut m = mock();
    let mut s = policy::initial();
    m.remote = None;
    policy::tick(&mut m, &mut s, 9, REV, prefs);
    assert_eq!((s.app_at, s.check_at), (3600, 300));
    m.remote = Some(REV + 1);
    m.stamp += 1;
    m.patched = false;
    for now in [299, 301, 600, 901, 1200] {
        policy::tick(&mut m, &mut s, now, REV, prefs);
    }
    assert_eq!((m.calls, m.checks), (1, 5));
    assert!(matches!(
        &m.notices[..],
        [Event::Installed, Event::Release(_)]
    ));
    policy::tick(&mut m, &mut s, 3600, REV, prefs);
    assert_eq!(m.calls, 2);
    assert_eq!(panel::duration(1440).split_whitespace().next(), Some("24"));
}

#[test]
fn fast_defaults_retry_transient_failures_only() {
    let mut m = mock();
    let mut s = policy::initial();
    m.fail = true;
    for now in [0, 61, 120, 180, 240] {
        policy::tick(&mut m, &mut s, now, REV, policy::defaults());
    }
    assert_eq!((m.calls, m.checks), (1, 1));
    assert_eq!((s.app_at, s.check_at), (300, 900));
    m.fail = false;
    policy::tick(&mut m, &mut s, 300, REV, policy::defaults());
    assert!(m.patched);
    assert_eq!(m.calls, 2);
}
