use std::{env, fs, path::PathBuf};
fn main() {
    println!("cargo:rerun-if-changed=src/lib.rt");
    println!("cargo:rerun-if-env-changed=SKVOZA_REV");
    println!("cargo:rerun-if-env-changed=SKVOZA_WORKERS");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let source = fs::read_to_string("src/lib.rt")
        .unwrap()
        .replace("\r\n", "\n");
    let policy = source
        .strip_prefix("#![dialect(Rust)]\n")
        .expect("Expected Rattle Rust dialect");
    fs::write(out.join("policy.rs"), policy).unwrap();
    let revision = env::var("SKVOZA_REV").unwrap_or_else(|_| "9".into());
    let hashes = env::var("SKVOZA_WORKERS").unwrap_or_else(|_| "[[0;32];2]".into());
    assert!(hashes
        .chars()
        .all(|ch| ch.is_ascii_digit() || " [],;".contains(ch)));
    fs::write(
        out.join("revision.in"),
        revision.parse::<u32>().unwrap().to_string(),
    )
    .unwrap();
    fs::write(out.join("workers.in"), hashes).unwrap();
    println!("cargo:rustc-link-arg=/Brepro");
}
