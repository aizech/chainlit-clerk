// CA1 theme overrides for Chainlit (MUI inline style override + profile nav)
(function () {
    const CA1_PRIMARY = '#c9dfe9';       // Alice Blue
    const CA1_PRIMARY_ACTIVE = '#a8c8d8'; // Alice Blue Active
    const CA1_ON_PRIMARY = '#212121';     // Ink

    // Pink/magenta/red values that Chainlit uses by default
    // Chainlit default: #f9685d (coral-pink), also covers common MUI pinks
    const PINK_PATTERNS = [
        /^rgb\(249,\s*104,\s*93\)/i,   // #f9685d — Chainlit default
        /^rgb\(233,\s*30,\s*99\)/i,    // #e91e63
        /^rgb\(244,\s*67,\s*80\)/i,    // #f44350
        /^rgb\(236,\s*64,\s*122\)/i,   // #ec407a
        /^rgb\(244,\s*67,\s*54\)/i,    // #f44336
        /^rgb\(255,\s*64,\s*129\)/i,   // #ff4081
        /^#f9685d/i,
        /^#(f4435[0-9a-f]|ec407a|e91e63|ff4081|ff1744|ff5252)/i,
        /^hsl\(340/i,
    ];

    function isPink(color) {
        return color && PINK_PATTERNS.some(p => p.test(color.replace(/\s/g, '')));
    }

    function fixElement(el) {
        if (el.dataset.ca1Fixed) return;
        const bg = el.style.backgroundColor || el.style.background;
        if (isPink(bg)) {
            el.style.backgroundColor = CA1_PRIMARY;
            el.style.background = CA1_PRIMARY;
            el.style.color = CA1_ON_PRIMARY;
            el.dataset.ca1Fixed = '1';
        }
        // Also check computed style (catches MUI CSS-in-JS classes)
        const computed = window.getComputedStyle(el).backgroundColor;
        if (!el.dataset.ca1Fixed && isPink(computed)) {
            el.style.backgroundColor = CA1_PRIMARY + ' !important';
            el.style.setProperty('background-color', CA1_PRIMARY, 'important');
            el.style.setProperty('color', CA1_ON_PRIMARY, 'important');
            el.dataset.ca1Fixed = '1';
        }
    }

    function patchColors() {
        // Target buttons and avatar elements
        document.querySelectorAll('button, [role="button"], div[class*="Avatar"], span[class*="Avatar"]')
            .forEach(fixElement);
    }

    // Profile menu patch — make username in user dropdown clickable
    const PROFILE_URL = '/profile';
    // Keywords for items that belong to other menus (theme toggle, settings,
    // logout, etc.). Matched as substrings so multi-word labels like
    // "Dark theme" or "Helles Design" are skipped, not mistaken for a username.
    const SKIP_KEYWORDS = [
        // English
        'light', 'dark', 'system', 'auto', 'theme', 'mode',
        'appearance', 'logout', 'log out', 'sign out', 'settings',
        // German (Chainlit theme menu: "Helles/Dunkles/System Design")
        'design', 'helles', 'dunkles', 'abmelden', 'einstellungen',
    ];

    // Interactive controls that must never be treated as a clickable username.
    const CONTROL_SELECTOR =
        'a, button, input, svg, [role="switch"], [role="menuitemradio"], ' +
        '[role="menuitemcheckbox"], [role="button"]';

    function isControlItem(item) {
        // Any item that contains an interactive control (theme toggle, settings,
        // logout button, etc.) is NOT a username row.
        if (item.querySelector(CONTROL_SELECTOR)) return true;
        const meta = (
            (item.getAttribute('aria-label') || '') + ' ' +
            (item.getAttribute('title') || '')
        ).toLowerCase();
        return SKIP_KEYWORDS.some((kw) => meta.includes(kw));
    }

    function patchUserMenu() {
        // Only target items inside [role="menu"] — NOT [role="presentation"] which is too broad
        // and catches the theme toggle dropdown.
        const menuItems = document.querySelectorAll('[role="menu"] li, [role="menu"] [role="menuitem"]');
        menuItems.forEach((item) => {
            if (item.dataset.profilePatched) return;
            // Skip anything that holds a control (theme toggle/settings/logout).
            if (isControlItem(item)) return;
            const text = item.textContent.trim();
            if (!text) return;
            // Skip theme toggle options and other non-user items by label text.
            const lower = text.toLowerCase();
            if (SKIP_KEYWORDS.some((kw) => lower.includes(kw))) return;
            // Strict: only an email row is treated as the account link. The theme
            // toggle ("Toggle theme" / "Helles Design") never contains '@', so it
            // can never be hijacked. The header already has a dedicated profile
            // icon as a fallback for accounts without an email label.
            if (!text.includes('@')) return;
            item.dataset.profilePatched = 'true';
            item.style.cursor = 'pointer';
            item.style.textDecoration = 'underline';
            item.title = 'View account';
            item.addEventListener('click', (e) => {
                // Defensive: ignore clicks that land on a nested control.
                if (e.target.closest(CONTROL_SELECTOR)) return;
                window.location.href = PROFILE_URL;
            });
        });
    }

    const observer = new MutationObserver(() => {
        patchColors();
        patchUserMenu();
    });

    document.addEventListener('DOMContentLoaded', () => {
        patchColors();
        observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class'] });
    });

    // Also run immediately and after short delays for initial render
    setTimeout(patchColors, 500);
    setTimeout(patchColors, 1500);
    setTimeout(patchColors, 3000);

    // ── Full-width chat layout ──────────────────────────────────────────────
    // Chainlit injects style="max-width: min(48rem, 100vw)" (or 60rem in wide
    // layout) via React. We override it by injecting a <style> tag (beats CSS
    // file cache) AND by directly setting the property on each matching element.
    (function injectFullWidthStyle() {
        const style = document.createElement('style');
        style.id = 'ca1-full-width';
        style.textContent = [
            'body{width:100%!important;}',
            '#root{flex:1 1 auto!important;width:100%!important;}',
            // Composer/message container: 90% only on desktop, full width on mobile.
            '@media(min-width:641px){',
            '[style*="max-width: min(60rem"],[style*="max-width:min(60rem"],',
            '[style*="max-width: min(48rem"],[style*="max-width:min(48rem"]',
            '{max-width:90%!important;width:90%!important;}',
            '}',
            '@media(max-width:640px){',
            '[style*="max-width: min(60rem"],[style*="max-width:min(60rem"],',
            '[style*="max-width: min(48rem"],[style*="max-width:min(48rem"]',
            '{max-width:100%!important;width:100%!important;}',
            '}',
            'main>div,main>div>div{max-width:100%!important;}',
        ].join('\n');
        document.head.appendChild(style);
    })();

    function fixChatWidth() {
        const root = document.getElementById('root');
        if (root) {
            root.style.setProperty('flex', '1 1 auto', 'important');
            root.style.setProperty('width', '100%', 'important');
        }
        // 90% on desktop for readability; full width on mobile (<=640px).
        const targetWidth = window.innerWidth <= 640 ? '100%' : '90%';
        document.querySelectorAll('[style*="max-width"]').forEach(el => {
            const s = el.getAttribute('style') || '';
            if (s.includes('min(60rem') || s.includes('min(48rem') ||
                el.dataset.ca1WidthFixed) {
                el.style.setProperty('max-width', targetWidth, 'important');
                el.style.setProperty('width', targetWidth, 'important');
                el.dataset.ca1WidthFixed = '1';
            }
        });
    }

    // Re-apply on viewport resize so rotating/resizing toggles the width.
    window.addEventListener('resize', fixChatWidth);

    document.addEventListener('DOMContentLoaded', fixChatWidth);
    setTimeout(fixChatWidth, 200);
    setTimeout(fixChatWidth, 600);
    setTimeout(fixChatWidth, 1500);

    const widthObserver = new MutationObserver(fixChatWidth);
    document.addEventListener('DOMContentLoaded', () => {
        widthObserver.observe(document.body, { childList: true, subtree: true, attributeFilter: ['style'] });
    });
})();
