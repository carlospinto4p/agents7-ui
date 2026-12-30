mod backend;
mod settings;

use std::path::PathBuf;
use std::sync::Mutex;

use tauri::{App, AppHandle, Manager, State, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder};
use tauri_plugin_dialog::DialogExt;

use backend::{Address, Backend};
use settings::Settings;

fn settings_file(app: &AppHandle) -> Result<PathBuf, String> {
    let folder = app.path().app_config_dir().map_err(|e| e.to_string())?;
    Ok(folder.join("settings.json"))
}

/// Where the page finds the Python backend, starting it if needed. An error
/// is text for the screen.
// `async` keeps the wait off the thread that draws the window.
#[tauri::command(async)]
fn backend(app: AppHandle, backend: State<'_, Mutex<Backend>>) -> Result<Address, String> {
    let settings = Settings::load(&settings_file(&app)?)?;
    // A panic in an earlier request leaves nothing worth refusing over.
    let mut backend = backend.lock().unwrap_or_else(|e| e.into_inner());
    backend.address(settings.agents_folder.as_deref())
}

/// The folder the agents come from, or nothing before one is chosen.
#[tauri::command(async)]
fn agents_folder(app: AppHandle) -> Result<Option<PathBuf>, String> {
    Ok(Settings::load(&settings_file(&app)?)?.agents_folder)
}

/// Ask for the agents folder with the desktop's own window, remember it, and
/// end the backend, which reads it only when it starts. `false` means that
/// the user closed the window without choosing.
#[tauri::command(async)]
fn choose_agents_folder(
    window: WebviewWindow,
    backend: State<'_, Mutex<Backend>>,
) -> Result<bool, String> {
    let file = settings_file(window.app_handle())?;
    let mut settings = Settings::load(&file)?;
    let mut dialog = window
        .dialog()
        .file()
        .set_title("Choose your agents folder")
        .set_parent(&window);
    if let Some(folder) = &settings.agents_folder {
        dialog = dialog.set_directory(folder);
    }
    let Some(folder) = dialog.blocking_pick_folder() else {
        return Ok(false);
    };
    settings.agents_folder = Some(folder.into_path().map_err(|e| e.to_string())?);
    settings.save(&file)?;
    backend.lock().unwrap_or_else(|e| e.into_inner()).stop();
    Ok(true)
}

/// Save `text` where the user says, suggesting the name `name`. The window
/// has no downloads of its own. `false` means that the user chose no place.
#[tauri::command(async)]
fn save_text(window: WebviewWindow, name: &str, text: &str) -> Result<bool, String> {
    let chosen = window
        .dialog()
        .file()
        .set_file_name(name)
        .set_parent(&window)
        .blocking_save_file();
    let Some(file) = chosen else {
        return Ok(false);
    };
    let file = file.into_path().map_err(|e| e.to_string())?;
    std::fs::write(&file, text).map_err(|e| format!("Could not write {}: {e}", file.display()))?;
    Ok(true)
}

/// Whether a link leaves the app. Such a link opens in the browser: in the
/// window it would replace the app, which has no button to come back.
fn is_outside(url: &Url) -> bool {
    match url.scheme() {
        "http" | "https" => {
            // The page itself, under `tauri dev`.
            let dev = cfg!(debug_assertions) && url.port() == Some(5186);
            !(dev && url.host_str() == Some("localhost"))
        }
        scheme => scheme == "mailto",
    }
}

/// Open the window of `tauri.conf.json`, which cannot say what to do with
/// links and so leaves it to be created here.
fn open_window(app: &App) -> tauri::Result<()> {
    let mut config = app.config().app.windows[0].clone();
    // For `scripts/headless_shot.sh`, which cannot click.
    if let (true, Ok(page)) = (cfg!(debug_assertions), std::env::var("AGENTS7_UI_PAGE")) {
        config.url = WebviewUrl::App(format!("index.html#/{page}").into());
    }
    WebviewWindowBuilder::from_config(app, &config)?
        .on_navigation(|url| {
            let outside = is_outside(url);
            if outside {
                if let Err(e) = tauri_plugin_opener::open_url(url, None::<&str>) {
                    eprintln!("could not open {url}: {e}");
                }
            }
            !outside
        })
        .build()?;
    Ok(())
}

fn show_main(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        for result in [window.unminimize(), window.show(), window.set_focus()] {
            if let Err(e) = result {
                eprintln!("could not show the window: {e}");
            }
        }
    }
}

pub fn run() {
    tauri::Builder::default()
        // Must be the first plugin. A second launch exits at once and the
        // window already open comes forward.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            show_main(app)
        }))
        .plugin(tauri_plugin_dialog::init())
        .manage(Mutex::new(Backend::default()))
        .invoke_handler(tauri::generate_handler![
            backend,
            agents_folder,
            choose_agents_folder,
            save_text
        ])
        .setup(|app| Ok(open_window(app)?))
        .run(tauri::generate_context!())
        .expect("error while running agents7-ui");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_links_to_other_places_leave_the_app() {
        let outside = |url: &str| is_outside(&url.parse().unwrap());
        assert!(outside("https://github.com/"));
        assert!(outside("mailto:someone@example.com"));
        assert!(!outside("tauri://localhost/#/reads"));
        assert!(!outside("about:blank"));
    }
}
