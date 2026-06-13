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
    // Texts that belong to other menus (theme toggle, etc.) — skip these
    const SKIP_TEXTS = new Set(['light', 'dark', 'system', 'auto', 'theme', 'logout', 'sign out', 'settings']);

    function patchUserMenu() {
        // Only target items inside [role="menu"] — NOT [role="presentation"] which is too broad
        // and catches the theme toggle dropdown
        const menuItems = document.querySelectorAll('[role="menu"] li, [role="menu"] [role="menuitem"]');
        menuItems.forEach((item) => {
            if (item.querySelector('a, button')) return;
            if (item.dataset.profilePatched) return;
            const text = item.textContent.trim();
            if (!text) return;
            // Skip theme toggle options and other non-user items
            if (SKIP_TEXTS.has(text.toLowerCase())) return;
            // Must look like a name or email (contains letter + space or @)
            if (!text.includes(' ') && !text.includes('@')) return;
            item.dataset.profilePatched = 'true';
            item.style.cursor = 'pointer';
            item.style.textDecoration = 'underline';
            item.title = 'View account';
            item.addEventListener('click', () => { window.location.href = PROFILE_URL; });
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
})();
