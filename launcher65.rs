// SPDX-License-Identifier: Apache-2.0
#![windows_subsystem = "windows"]
use std::{env, ffi::OsStr, io, os::windows::ffi::OsStrExt, path::PathBuf, process::Command};

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(owner: isize, text: *const u16, title: *const u16, flags: u32) -> i32;
}

fn start() -> io::Result<()> {
    let exe = env::current_exe()?;
    let here = exe.parent().unwrap();
    let root = if cfg!(dev_launcher) {
        here.join(if cfg!(stage71) {"build/v71/Inspected"}
            else if cfg!(stage68) {"build/v68/Inspected"}
            else if cfg!(stage67) {"build/v67/Review67"}
            else if cfg!(stage66) {"build/v66/OpenStage Author"} else {"build/v65/OpenStage Author"})
    } else { here.to_owned() };
    let mut args = env::args_os().skip(1);
    if cfg!(author_launcher) {
        if args.next().is_some() {
            return Err(io::Error::other("Open the course from the Author window."));
        }
        Command::new(root.join("openstage-editor.exe")).current_dir(&root).spawn()?;
        return Ok(());
    }
    let folder = if cfg!(dev_launcher) {root.join("Avatar")} else {root};
    let entry = folder.join("OpenStage_Avatar.pyw");
    if !entry.is_file() {return Err(io::Error::other("The Avatar application is missing."));}
    let mut app = Command::new(folder.join("Runtime/Python/pythonw.exe"));
    app.current_dir(&folder).arg("-I").arg("-B").arg(entry);
    if let Some(arg) = args.next() {
        let file = PathBuf::from(arg);
        if args.next().is_some() || !file.extension().is_some_and(|s|s.eq_ignore_ascii_case("osavatar")) {
            return Err(io::Error::other("Select one .osavatar project."));
        }
        let full = std::path::absolute(file)?;
        if !full.is_file() {return Err(io::Error::other("The selected project is unavailable."));}
        app.arg(full);
    }
    app.spawn()?;
    Ok(())
}
fn wide(s: &str) -> Vec<u16> {OsStr::new(s).encode_wide().chain(Some(0)).collect()}
fn main() {
    if let Err(error) = start() {
        let text = wide(&format!("Unable to start OpenStage.\n\n{error}"));
        let title = wide("OpenStage");
        unsafe { MessageBoxW(0,text.as_ptr(),title.as_ptr(),0x10); }
        std::process::exit(1);
    }
}
