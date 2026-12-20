use std::collections::{HashMap, HashSet};
use std::env;
use std::fs::{self, Metadata};
use std::io::{self, Write};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};

const NON_STORAGE_FILESYSTEMS: &[&str] = &[
    "proc",
    "sysfs",
    "devtmpfs",
    "devpts",
    "tmpfs",
    "cgroup",
    "cgroup2",
    "pstore",
    "securityfs",
    "debugfs",
    "tracefs",
    "configfs",
    "fusectl",
    "mqueue",
    "hugetlbfs",
    "rpc_pipefs",
    "autofs",
    "binfmt_misc",
    "efivarfs",
    "bpf",
    "fuse.portal",
    "fuse.gvfsd-fuse",
];
const EXCLUDED_DIRECTORY_NAMES: &[&str] = &[
    ".android",
    ".cache",
    ".config",
    ".local",
    ".minecraft",
    ".steam",
    ".tlauncher",
    ".var",
    "android-studio",
    "app",
    "appimage",
    "appimages",
    "applications",
    "apps",
    "asset",
    "assets",
    "bin",
    "build",
    "curseforge",
    "dist",
    "flatpak",
    "jre",
    "lib",
    "minecraft",
    "modrinth",
    "multimc",
    "node_modules",
    "opt",
    "plugins",
    "prismlauncher",
    "plugin",
    "resources",
    "resource",
    "extension",
    "extensions",
    "shader",
    "shaders",
    "share",
    "site-packages",
    "snap",
    "steamapps",
    "target",
    "textures",
    "vendor",
];

#[derive(Default)]
struct DirectoryRecord {
    modified: (i64, i64),
    videos: Vec<PathBuf>,
}

#[derive(Default)]
struct Index {
    directories: HashMap<PathBuf, DirectoryRecord>,
    children: HashMap<PathBuf, HashSet<PathBuf>>,
}

fn hex_encode(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut output = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        output.push(HEX[(byte >> 4) as usize] as char);
        output.push(HEX[(byte & 0x0f) as usize] as char);
    }
    output
}

fn hex_decode(value: &str) -> Option<Vec<u8>> {
    if value.len() % 2 != 0 {
        return None;
    }
    let mut output = Vec::with_capacity(value.len() / 2);
    for pair in value.as_bytes().chunks_exact(2) {
        let digit = |byte: u8| match byte {
            b'0'..=b'9' => Some(byte - b'0'),
            b'a'..=b'f' => Some(byte - b'a' + 10),
            b'A'..=b'F' => Some(byte - b'A' + 10),
            _ => None,
        };
        output.push((digit(pair[0])? << 4) | digit(pair[1])?);
    }
    Some(output)
}

fn encode_path(path: &Path) -> String {
    hex_encode(path.as_os_str().as_bytes())
}

fn decode_path(value: &str) -> Option<PathBuf> {
    Some(PathBuf::from(std::ffi::OsString::from_vec(hex_decode(
        value,
    )?)))
}

fn decode_mount_field(field: &str) -> String {
    let bytes = field.as_bytes();
    let mut decoded = Vec::with_capacity(bytes.len());
    let mut index = 0;
    while index < bytes.len() {
        if bytes[index] == b'\\'
            && index + 3 < bytes.len()
            && bytes[index + 1..index + 4]
                .iter()
                .all(|byte| (b'0'..=b'7').contains(byte))
        {
            let value = (bytes[index + 1] - b'0') * 64
                + (bytes[index + 2] - b'0') * 8
                + (bytes[index + 3] - b'0');
            decoded.push(value);
            index += 4;
        } else {
            decoded.push(bytes[index]);
            index += 1;
        }
    }
    String::from_utf8_lossy(&decoded).into_owned()
}

fn mounted_filesystems() -> (Vec<PathBuf>, HashSet<PathBuf>) {
    let mut storage_mounts = HashSet::new();
    let mut ignored_mounts = HashSet::new();
    let Ok(contents) = fs::read_to_string("/proc/self/mounts") else {
        return (vec![PathBuf::from("/")], ignored_mounts);
    };
    for line in contents.lines() {
        let fields: Vec<&str> = line.split_whitespace().collect();
        if fields.len() < 3 {
            continue;
        }
        let mount = PathBuf::from(decode_mount_field(fields[1]));
        if NON_STORAGE_FILESYSTEMS.contains(&fields[2]) {
            ignored_mounts.insert(mount);
        } else {
            storage_mounts.insert(mount);
        }
    }
    storage_mounts.insert(PathBuf::from("/"));
    let mut roots: Vec<PathBuf> = storage_mounts.iter().cloned().collect();
    roots.sort();
    (roots, ignored_mounts)
}

fn is_video(path: &Path) -> bool {
    let Some(extension) = path.extension().and_then(|value| value.to_str()) else {
        return false;
    };
    if !extension.eq_ignore_ascii_case("mp4") {
        return false;
    }
    let name = path
        .file_name()
        .and_then(|value| value.to_str())
        .unwrap_or("");
    let lower = name.to_ascii_lowercase();
    !lower.ends_with(".part")
        && !lower.ends_with(".ytdl")
        && !lower.rsplit_once(".f").is_some_and(|(_, tail)| {
            let stem = tail.split('.').next().unwrap_or("");
            !stem.is_empty()
                && stem
                    .chars()
                    .all(|character| character.is_ascii_digit() || character == '-')
        })
}

fn is_excluded_directory(path: &Path) -> bool {
    path.components().any(|component| {
        let name = component.as_os_str().to_string_lossy().to_ascii_lowercase();
        EXCLUDED_DIRECTORY_NAMES.contains(&name.as_str())
            || name
                .split(|character: char| !character.is_ascii_alphanumeric())
                .any(|part| matches!(part, "mod" | "mods" | "modpack" | "modpacks"))
    })
}

fn modified(metadata: &Metadata) -> (i64, i64) {
    (metadata.mtime(), metadata.mtime_nsec())
}

fn load_index(cache_path: Option<&Path>) -> (Index, HashSet<PathBuf>) {
    let mut index = Index::default();
    let mut cached_roots = HashSet::new();
    let Some(cache_path) = cache_path else {
        return (index, cached_roots);
    };
    let Ok(contents) = fs::read_to_string(cache_path) else {
        return (index, cached_roots);
    };
    for line in contents.lines() {
        let fields: Vec<&str> = line.split('\t').collect();
        match fields.as_slice() {
            ["R", path] => {
                if let Some(path) = decode_path(path) {
                    cached_roots.insert(path);
                }
            }
            ["D", path, seconds, nanos] => {
                let (Some(path), Ok(seconds), Ok(nanos)) = (
                    decode_path(path),
                    seconds.parse::<i64>(),
                    nanos.parse::<i64>(),
                ) else {
                    continue;
                };
                index.directories.entry(path).or_default().modified = (seconds, nanos);
            }
            ["V", directory, path] => {
                let (Some(directory), Some(path)) = (decode_path(directory), decode_path(path))
                else {
                    continue;
                };
                index
                    .directories
                    .entry(directory)
                    .or_default()
                    .videos
                    .push(path);
            }
            _ => {}
        }
    }
    let mut child_links = Vec::new();
    for directory in index.directories.keys() {
        if let Some(parent) = directory.parent() {
            child_links.push((parent.to_path_buf(), directory.clone()));
        }
    }
    for (parent, child) in child_links {
        index.children.entry(parent).or_default().insert(child);
    }
    (index, cached_roots)
}

fn remove_subtree(index: &mut Index, root: &Path) {
    let removed: Vec<PathBuf> = index
        .directories
        .keys()
        .filter(|directory| directory.starts_with(root))
        .cloned()
        .collect();
    for directory in removed {
        index.directories.remove(&directory);
        index.children.remove(&directory);
        if let Some(parent) = directory.parent() {
            if let Some(siblings) = index.children.get_mut(parent) {
                siblings.remove(&directory);
            }
        }
    }
}

fn scan_directory(
    directory: &Path,
    root: &Path,
    storage_mounts: &HashSet<PathBuf>,
    ignored_mounts: &HashSet<PathBuf>,
    index: &mut Index,
) {
    if is_excluded_directory(directory)
        || (directory != root
            && (storage_mounts.contains(directory) || ignored_mounts.contains(directory)))
    {
        return;
    }
    let Ok(metadata) = fs::metadata(directory) else {
        return;
    };
    let stamp = modified(&metadata);
    if index
        .directories
        .get(directory)
        .is_some_and(|record| record.modified == stamp)
    {
        let cached_children: Vec<PathBuf> = index
            .children
            .get(directory)
            .map(|children| children.iter().cloned().collect())
            .unwrap_or_default();
        for child in cached_children {
            scan_directory(&child, root, storage_mounts, ignored_mounts, index);
        }
        return;
    }
    let Ok(entries) = fs::read_dir(directory) else {
        return;
    };
    let mut immediate_videos = Vec::new();
    let mut child_directories = HashSet::new();
    for entry in entries.flatten() {
        let path = entry.path();
        let Ok(kind) = entry.file_type() else {
            continue;
        };
        if kind.is_dir() {
            child_directories.insert(path.clone());
        } else if kind.is_file() && is_video(&path) {
            immediate_videos.push(path);
        }
    }

    let old_children: Vec<PathBuf> = index
        .children
        .get(directory)
        .map(|children| children.iter().cloned().collect())
        .unwrap_or_default();
    for old_child in old_children {
        if !child_directories.contains(&old_child) {
            remove_subtree(index, &old_child);
        }
    }

    index.directories.insert(
        directory.to_path_buf(),
        DirectoryRecord {
            modified: stamp,
            videos: immediate_videos,
        },
    );
    index
        .children
        .insert(directory.to_path_buf(), child_directories.clone());
    for child in child_directories {
        scan_directory(&child, root, storage_mounts, ignored_mounts, index);
    }
}

fn save_index(cache_path: Option<&Path>, roots: &[PathBuf], index: &Index) -> io::Result<()> {
    let Some(cache_path) = cache_path else {
        return Ok(());
    };
    if let Some(parent) = cache_path.parent() {
        fs::create_dir_all(parent)?;
    }
    let temporary = cache_path.with_extension("tmp");
    let mut output = fs::File::create(&temporary)?;
    for root in roots {
        writeln!(output, "R\t{}", encode_path(root))?;
    }
    let mut directories: Vec<&PathBuf> = index.directories.keys().collect();
    directories.sort();
    for directory in directories {
        let record = &index.directories[directory];
        writeln!(
            output,
            "D\t{}\t{}\t{}",
            encode_path(directory),
            record.modified.0,
            record.modified.1
        )?;
        for video in &record.videos {
            writeln!(
                output,
                "V\t{}\t{}",
                encode_path(directory),
                encode_path(video)
            )?;
        }
    }
    output.sync_all()?;
    fs::rename(temporary, cache_path)?;
    Ok(())
}

fn write_video_paths(index: &Index) -> io::Result<()> {
    let mut found = HashSet::new();
    for record in index.directories.values() {
        found.extend(record.videos.iter().cloned());
    }
    let mut paths: Vec<PathBuf> = found.into_iter().collect();
    paths.sort_by(|left, right| {
        left.file_name()
            .unwrap_or_default()
            .to_string_lossy()
            .to_lowercase()
            .cmp(
                &right
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .to_lowercase(),
            )
            .then_with(|| left.cmp(right))
    });
    let stdout = io::stdout();
    let mut output = stdout.lock();
    for path in paths {
        output.write_all(path.as_os_str().as_bytes())?;
        output.write_all(&[0])?;
    }
    Ok(())
}

fn run() -> io::Result<()> {
    let mut arguments = env::args_os().skip(1);
    let mut cache_path = None;
    let mut explicit_roots = Vec::new();
    let mut cached_only = false;
    while let Some(argument) = arguments.next() {
        if argument == "--cache" {
            cache_path = arguments.next().map(PathBuf::from);
        } else if argument == "--cached-only" {
            cached_only = true;
        } else if argument == "--root" {
            if let Some(root) = arguments.next() {
                explicit_roots.push(PathBuf::from(root));
            }
        } else {
            explicit_roots.push(PathBuf::from(argument));
        }
    }

    let (roots, ignored_mounts) = if explicit_roots.is_empty() {
        mounted_filesystems()
    } else {
        (explicit_roots, HashSet::new())
    };
    let storage_mounts: HashSet<PathBuf> = roots.iter().cloned().collect();
    let (mut index, cached_roots) = load_index(cache_path.as_deref());
    if cached_only {
        for old_root in cached_roots.difference(&storage_mounts) {
            remove_subtree(&mut index, old_root);
        }
        return write_video_paths(&index);
    }
    for old_root in cached_roots.difference(&storage_mounts) {
        remove_subtree(&mut index, old_root);
    }
    for root in &roots {
        scan_directory(root, root, &storage_mounts, &ignored_mounts, &mut index);
    }

    save_index(cache_path.as_deref(), &roots, &index)?;
    write_video_paths(&index)
}

fn main() {
    if let Err(error) = run() {
        eprintln!("video scan failed: {error}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::{is_excluded_directory, is_video};
    use std::path::Path;

    #[test]
    fn excludes_game_mod_and_application_assets() {
        assert!(is_excluded_directory(Path::new(
            "/home/user/.minecraft/mods"
        )));
        assert!(is_excluded_directory(Path::new(
            "/home/user/Downloads/Some Mod/assets"
        )));
        assert!(is_excluded_directory(Path::new("/opt/editor/resources")));
        assert!(is_excluded_directory(Path::new(
            "/home/user/.local/share/Steam"
        )));
    }

    #[test]
    fn keeps_regular_video_folders() {
        assert!(!is_excluded_directory(Path::new("/home/user/Videos/Clips")));
        assert!(!is_excluded_directory(Path::new(
            "/home/user/Downloads/Movies"
        )));
        assert!(is_video(Path::new("recording.MP4")));
    }
}
