/* This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

// BrowseMe: sin páginas de bienvenida remotas.
pref("startup.homepage_override_url", "");
pref("startup.homepage_welcome_url", "");
pref("startup.homepage_welcome_url.additional", "");

// El actualizador no se compila en la etapa 1 (--disable-updater). Estas
// direcciones solo se muestran como ayuda manual.
pref("app.update.interval", 86400);
pref("app.update.promptWaitTime", 86400);
pref("app.update.url.manual", "https://github.com/AiMontero/BrowseMe");
pref("app.update.url.details", "https://github.com/AiMontero/BrowseMe");
pref("app.update.checkInstallTime.days", 2);
pref("app.update.badgeWaitTime", 0);

pref("devtools.selfxss.count", 5);

// Firefox muestra en Windows y macOS, al primer inicio, los Términos de uso de
// Mozilla y abre su aviso de privacidad. No corresponden a BrowseMe.
pref("browser.preonboarding.enabled", false);
