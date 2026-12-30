//! What the app remembers between launches, in a JSON file.

use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

#[derive(Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Settings {
    /// The folder the backend lists agents from.
    pub agents_folder: Option<PathBuf>,
}

impl Settings {
    /// The settings in `file`. Without a file there are none; a file that
    /// cannot be read is an error, so that saving never replaces it unseen.
    pub fn load(file: &Path) -> Result<Self, String> {
        let failed = |e: &dyn std::fmt::Display| format!("Could not read {}: {e}", file.display());
        match fs::read_to_string(file) {
            Ok(text) => serde_json::from_str(&text).map_err(|e| failed(&e)),
            Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(Self::default()),
            Err(e) => Err(failed(&e)),
        }
    }

    pub fn save(&self, file: &Path) -> Result<(), String> {
        let text = serde_json::to_string_pretty(self).map_err(|e| e.to_string())?;
        file.parent()
            .map_or(Ok(()), fs::create_dir_all)
            .and_then(|()| fs::write(file, text))
            .map_err(|e| format!("Could not write {}: {e}", file.display()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn remembers_the_folder_and_refuses_a_broken_file() {
        let folder = std::env::temp_dir().join(format!("agents7-ui-{}", std::process::id()));
        let file = folder.join("deeper/settings.json");
        assert_eq!(Settings::load(&file), Ok(Settings::default()));

        let chosen = Settings {
            agents_folder: Some("/some/agents".into()),
        };
        chosen.save(&file).unwrap();
        assert_eq!(Settings::load(&file), Ok(chosen));

        fs::write(&file, "{").unwrap();
        let error = Settings::load(&file).unwrap_err();
        fs::remove_dir_all(&folder).unwrap();
        assert!(error.contains("settings.json"), "{error}");
    }
}
