//! LIPEGA: Fernwartung meldet sich beim HelpDesk (support.lipega.org).
//!
//! Das Zeichen des Tickets steckt im Dateinamen der EXE
//! (`LIPEGA-Fernwartung-<zeichen>.exe`, unter Windows über den Portable-Packer in
//! `RUSTDESK_APPNAME`) oder – macOS – in der lokalen Option `lipega-zeichen`, die der
//! App-Link `lipega-fernwartung://zeichen/<zeichen>` setzt.
//!
//! - Melden: jede Minute RustDesk-ID, Betriebssystem, Version. Der Dienst nimmt sie nur
//!   während einer offenen Einladung des Admins an und meldet jede Einladung nur einmal.
//! - Sitzung: Beginn (Nutzer hat angenommen) und Ende einer Verbindung; die Dauer rechnet
//!   der Dienst.
//! Ohne Zeichen passiert nichts – der Client verhält sich wie gewohnt.

use hbb_common::{
    config::{Config, LocalConfig},
    log, tokio,
};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::time::Duration;

const DIENST: &str = "https://support.lipega.org/fernwartung";
const OPTION_ZEICHEN: &str = "lipega-zeichen";
const PRAEFIX: &str = "LIPEGA-Fernwartung-";
const ALPHABET: &str = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const ABSTAND: Duration = Duration::from_secs(60);

static GESTARTET: AtomicBool = AtomicBool::new(false);
/// Zahl der angenommenen, noch offenen Verbindungen (Datei-Übertragung zählt mit).
static OFFEN: AtomicUsize = AtomicUsize::new(0);

fn gueltig(z: &str) -> bool {
    z.len() == 16 && z.chars().all(|c| ALPHABET.contains(c))
}

/// Zeichen aus einem Dateinamen wie `LIPEGA-Fernwartung-ABCD…(1).exe`.
fn aus_dateiname(name: &str) -> Option<String> {
    let start = name.find(PRAEFIX)? + PRAEFIX.len();
    let z: String = name[start..].chars().take(16).collect();
    if gueltig(&z) {
        Some(z)
    } else {
        None
    }
}

/// Zeichen dieses Programms, falls es für ein Ticket heruntergeladen wurde.
pub fn zeichen() -> Option<String> {
    #[cfg(windows)]
    {
        if let Ok(n) = std::env::var(crate::common::PORTABLE_APPNAME_RUNTIME_ENV_KEY) {
            if let Some(z) = aus_dateiname(&n) {
                return Some(z);
            }
        }
        if let Ok(p) = std::env::current_exe() {
            if let Some(z) = p.file_name().and_then(|n| n.to_str()).and_then(aus_dateiname) {
                return Some(z);
            }
        }
    }
    // Aus der Datei: gesetzt wird die Option im Prozess der Oberfläche, gemeldet im Server-Prozess
    let z = LocalConfig::get_option_from_file(OPTION_ZEICHEN);
    if gueltig(&z) {
        Some(z)
    } else {
        None
    }
}

async fn senden(weg: &str, inhalt: serde_json::Value) -> Option<u16> {
    let url = format!("{}/{}", DIENST, weg);
    match crate::common::post_request_with_status(url, inhalt.to_string(), "").await {
        Ok((status, _)) => Some(status),
        Err(e) => {
            log::warn!("LIPEGA: {} nicht erreichbar: {}", weg, e);
            None
        }
    }
}

/// Startet das regelmäßige Melden (einmal je Prozess). Aufruf aus dem Server-Start.
pub fn starten() {
    if GESTARTET.swap(true, Ordering::SeqCst) {
        return;
    }
    tokio::spawn(async move {
        loop {
            if let Some(z) = zeichen() {
                let id = Config::get_id();
                if !id.is_empty() && Config::get_key_confirmed() {
                    let inhalt = serde_json::json!({
                        "zeichen": z,
                        "id": id,
                        "os": std::env::consts::OS,
                        "version": crate::VERSION,
                        "geraet": crate::common::hostname(),
                    });
                    match senden("melden", inhalt).await {
                        // Ticket geschlossen oder Zeichen unbekannt: nicht weiter fragen,
                        // bis ein neues Zeichen gesetzt wird (macOS-Link)
                        Some(404) => {
                            log::info!("LIPEGA: Zeichen nicht (mehr) gültig");
                            if LocalConfig::get_option_from_file(OPTION_ZEICHEN) == z {
                                LocalConfig::set_option(OPTION_ZEICHEN.to_owned(), String::new());
                            }
                        }
                        Some(s) if s >= 400 => log::warn!("LIPEGA: melden → {}", s),
                        _ => {}
                    }
                }
            }
            tokio::time::sleep(ABSTAND).await;
        }
    });
}

fn sitzung(ereignis: &'static str) {
    let Some(z) = zeichen() else { return };
    // Eigener Faden: Aufruf kommt auch aus Drop (ohne laufende Laufzeitumgebung)
    std::thread::spawn(move || {
        let Ok(rt) = tokio::runtime::Builder::new_current_thread().enable_all().build() else {
            return;
        };
        rt.block_on(async move {
            for _ in 0..3 {
                if senden("sitzung", serde_json::json!({ "zeichen": z, "ereignis": ereignis })).await.is_some() {
                    return;
                }
                tokio::time::sleep(Duration::from_secs(5)).await;
            }
        });
    });
}

/// Verbindung wurde vom Nutzer angenommen (erste offene Verbindung → Beginn).
pub fn angenommen() {
    if OFFEN.fetch_add(1, Ordering::SeqCst) == 0 {
        sitzung("angenommen");
    }
}

/// Angenommene Verbindung ist zu Ende (letzte offene Verbindung → Ende).
pub fn beendet() {
    let vorher = OFFEN
        .fetch_update(Ordering::SeqCst, Ordering::SeqCst, |n| n.checked_sub(1))
        .unwrap_or(0);
    if vorher == 1 {
        sitzung("beendet");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dateinamen() {
        assert_eq!(aus_dateiname("LIPEGA-Fernwartung-ABCDEFGHJKLMNPQR.exe").as_deref(), Some("ABCDEFGHJKLMNPQR"));
        assert_eq!(aus_dateiname(r"C:\Users\x\Downloads\LIPEGA-Fernwartung-ABCDEFGHJKLMNPQR (1).exe").as_deref(), Some("ABCDEFGHJKLMNPQR"));
        assert_eq!(aus_dateiname("LIPEGA-Fernwartung.exe"), None);
        assert_eq!(aus_dateiname("LIPEGA-Fernwartung-ABCDEFGHIJKLMNOP.exe"), None); // I, O
        assert_eq!(aus_dateiname("LIPEGA-Fernwartung-ABC.exe"), None);
    }
}
