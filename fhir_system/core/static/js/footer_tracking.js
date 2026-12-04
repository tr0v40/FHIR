
(function () {
    "use strict";

    // Evita inicializacao duplicada
    if (window.telixFooterTrackingInicializado) return;
    window.telixFooterTrackingInicializado = true;

    const DOMINIOS_PERMITIDOS = new Set([
        "www.telix.inf.br",
        "telix.inf.br"
    ]);

    const UTM_PADRAO = {
        utm_source: "tratamentos_telix",
        utm_medium: "referral",
        utm_campaign: "footer"
    };

    function normalizarTexto(texto) {
        return texto
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .trim()
            .replace(/[^a-z0-9]+/g, "_")
            .replace(/^_+|_+$/g, "");
    }

    function adicionarUTM(link) {
        try {
            const href = link.getAttribute("href");

            if (!href) return;

            const url = new URL(href, window.location.href);

            if (!["http:", "https:"].includes(url.protocol)) {
                return;
            }

            if (!DOMINIOS_PERMITIDOS.has(url.hostname)) {
                return;
            }

            const texto =
                link.textContent.trim() ||
                link.getAttribute("aria-label") ||
                link.getAttribute("title") ||
                decodeURIComponent(url.pathname);

            const parametros = {
                ...UTM_PADRAO,
                utm_content: normalizarTexto(texto) || "link_footer"
            };

            Object.entries(parametros).forEach(([chave, valor]) => {
                if (!url.searchParams.has(chave)) {
                    url.searchParams.set(chave, valor);
                }
            });

            if (link.href !== url.href) {
                link.href = url.href;
            }

        } catch (erro) {
            console.warn("Telix Footer Tracking:", erro);
        }
    }

    function atualizarLinks() {
        document
            .querySelectorAll("footer a[href]")
            .forEach(adicionarUTM);
    }

    function iniciar() {
        atualizarLinks();

        const observer = new MutationObserver(atualizarLinks);

        observer.observe(document.body, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ["href"]
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciar);
    } else {
        iniciar();
    }
})();
