// The Windows host uses only system DLLs. No browser, script engine or HTTP
// runtime is kept alive. HTTPS uses Windows' normal certificate validation.
use std::ffi::c_void;
use std::ptr::{null, null_mut};

type Handle = *mut c_void;
pub const LATEST: &str = "https://github.com/coremraz/AntiGravity-SKVOZA-UI/releases/latest";

#[link(name = "winhttp")]
extern "system" {
    fn WinHttpOpen(
        agent: *const u16,
        access: u32,
        proxy: *const u16,
        bypass: *const u16,
        flags: u32,
    ) -> Handle;
    fn WinHttpSetTimeouts(h: Handle, resolve: i32, connect: i32, send: i32, receive: i32) -> i32;
    fn WinHttpConnect(h: Handle, host: *const u16, port: u16, reserved: u32) -> Handle;
    fn WinHttpOpenRequest(
        h: Handle,
        verb: *const u16,
        path: *const u16,
        version: *const u16,
        referer: *const u16,
        accept: *const *const u16,
        flags: u32,
    ) -> Handle;
    fn WinHttpSetOption(h: Handle, opt: u32, buf: *const u32, len: u32) -> i32;
    fn WinHttpSendRequest(
        h: Handle,
        headers: *const u16,
        len: u32,
        data: Handle,
        size: u32,
        total: u32,
        ctx: usize,
    ) -> i32;
    fn WinHttpReceiveResponse(h: Handle, reserved: Handle) -> i32;
    fn WinHttpQueryHeaders(
        h: Handle,
        info: u32,
        name: *const u16,
        buf: Handle,
        size: *mut u32,
        index: *mut u32,
    ) -> i32;
    fn WinHttpCloseHandle(h: Handle) -> i32;
}
#[link(name = "shell32")]
extern "system" {
    fn ShellExecuteW(
        parent: Handle,
        operation: *const u16,
        file: *const u16,
        params: *const u16,
        dir: *const u16,
        show: i32,
    ) -> isize;
}
pub fn open_link(url: &str) {
    unsafe {
        ShellExecuteW(
            null_mut(),
            wide("open").as_ptr(),
            wide(url).as_ptr(),
            null(),
            null(),
            1,
        );
    }
}

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(owner: Handle, text: *const u16, title: *const u16, flags: u32) -> i32;
}
#[link(name = "kernel32")]
extern "system" {
    fn GetUserDefaultUILanguage() -> u16;
}
#[link(name = "bcrypt")]
extern "system" {
    fn BCryptOpenAlgorithmProvider(
        h: *mut Handle,
        name: *const u16,
        provider: *const u16,
        flags: u32,
    ) -> i32;
    fn BCryptHash(
        h: Handle,
        key: Handle,
        key_size: u32,
        data: *const u8,
        size: u32,
        digest: *mut u8,
        len: u32,
    ) -> i32;
    fn BCryptCloseAlgorithmProvider(h: Handle, flags: u32) -> i32;
}

fn wide(text: &str) -> Vec<u16> {
    text.encode_utf16().chain([0]).collect()
}

pub fn hash(data: &[u8]) -> Option<[u8; 32]> {
    let len = u32::try_from(data.len()).ok()?;
    let mut digest = [0; 32];
    let mut h = null_mut();
    unsafe {
        if BCryptOpenAlgorithmProvider(&mut h, wide("SHA256").as_ptr(), null(), 0) != 0 {
            return None;
        }
        let result = BCryptHash(
            h,
            null_mut(),
            0,
            data.as_ptr(),
            len,
            digest.as_mut_ptr(),
            32,
        );
        BCryptCloseAlgorithmProvider(h, 0);
        (result == 0).then_some(digest)
    }
}

struct Http(Handle);
impl Drop for Http {
    fn drop(&mut self) {
        unsafe {
            WinHttpCloseHandle(self.0);
        }
    }
}
fn checked(h: Handle) -> Option<Http> {
    if h.is_null() {
        None
    } else {
        Some(Http(h))
    }
}

pub fn latest() -> Option<u32> {
    // One HEAD, without following redirects. Only the canonical tag is parsed.
    unsafe {
        let session = checked(WinHttpOpen(
            wide("SKVOZA-AutoPatch").as_ptr(),
            4,
            null(),
            null(),
            0,
        ))?;
        if WinHttpSetTimeouts(session.0, 4000, 4000, 4000, 5000) == 0 {
            return None;
        }
        let conn = checked(WinHttpConnect(
            session.0,
            wide("github.com").as_ptr(),
            443,
            0,
        ))?;
        let path = wide("/coremraz/AntiGravity-SKVOZA-UI/releases/latest");
        let req = checked(WinHttpOpenRequest(
            conn.0,
            wide("HEAD").as_ptr(),
            path.as_ptr(),
            null(),
            null(),
            null(),
            0x00800000,
        ))?;
        let disable_redirects = 2u32;
        if WinHttpSetOption(req.0, 63, &disable_redirects, 4) == 0
            || WinHttpSendRequest(req.0, null(), 0, null_mut(), 0, 0, 0) == 0
            || WinHttpReceiveResponse(req.0, null_mut()) == 0
        {
            return None;
        }
        let mut status = 0u32;
        let mut length = 4u32;
        if WinHttpQueryHeaders(
            req.0,
            19 | 0x20000000,
            null(),
            (&mut status as *mut u32).cast(),
            &mut length,
            null_mut(),
        ) == 0
            || !matches!(status, 301 | 302 | 303 | 307 | 308)
        {
            return None;
        }
        let mut buf = [0u16; 512];
        length = (buf.len() * 2) as u32;
        if WinHttpQueryHeaders(
            req.0,
            33,
            null(),
            buf.as_mut_ptr().cast(),
            &mut length,
            null_mut(),
        ) == 0
        {
            return None;
        }
        let location = String::from_utf16(&buf[..length as usize / 2]).ok()?;
        super::policy::revision(&location)
    }
}

pub fn language<'a>(ru: &'a str, en: &'a str) -> &'a str {
    if unsafe { GetUserDefaultUILanguage() } & 1023 == 25 {
        ru
    } else {
        en
    }
}
pub fn dialog(text: &str, flags: u32) -> i32 {
    unsafe {
        MessageBoxW(
            null_mut(),
            wide(text).as_ptr(),
            wide("AntiGravity-SKVOZA-UI • AutoPatch").as_ptr(),
            flags,
        )
    }
}
