// SPDX-License-Identifier: Apache-2.0
// Disposable test harness for interrupted, concurrent sessions.
#[path="build/v39/author/editor/src-tauri/src/session66.rs"]
mod sessions;
fn main() {
    use std::{io::Write, path::PathBuf};
    let root=PathBuf::from(std::env::args_os().nth(1).unwrap());
    assert!(root.join(".qa66").is_file());
    if let Some(stem)=std::env::args().nth(2) {
        let (path,owner)=sessions::create(&root,&stem).unwrap();
        std::fs::write(path.join("scripts.json"),b"synthetic").unwrap();
        println!("ready");
        std::io::stdout().flush().unwrap();
        std::thread::sleep(std::time::Duration::from_secs(120));
        sessions::finish(&path,owner);
    } else {sessions::sweep(&root).unwrap();}
}
