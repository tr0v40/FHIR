(function () {
    "use strict";

    // Evita inicializacao duplicada
    if (window.telixFooterTrackingInicializado) return;
    window.telixFooterTrackingInicializado = true;

    // Google Analytics da plataforma de tratamentos
    const GA4_ID = "G-P7PH48G0MJ";

    const DOMINIOS_PERMITIDOS = new Set([
        "www.telix.inf.br",
        "telix.inf.br"
    ]);

    const UTM_PADRAO = {
        utm_source: "tratamentos_telix",
        utm_medium: "referral",
        utm_campaign: "footer"
    };

    // Normaliza o texto dos botoes
    function normalizarTexto(texto) {
        return texto
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .trim()
            .replace(/[^a-z0-9]+/g, "_")
            .replace(/^_+|_+$/g, "");
    }

    // Identifica o nome do botao
    function obterNomeBotao(link, url) {
        return (
            link.textContent.trim() ||
            link.getAttribute("aria-label") ||
            link.getAttribute("title") ||
            decodeURIComponent(url.pathname) ||
            "Link do rodape"
        );
    }

    // Valida o dominio de destino
    function obterUrlPermitida(link) {
        const href = link.getAttribute("href");

        if (!href) return null;

        const url = new URL(href, window.location.href);

        if (!["http:", "https:"].includes(url.protocol)) {
            return null;
        }

        if (!DOMINIOS_PERMITIDOS.has(url.hostname)) {
            return null;
        }

        return url;
    }

    // Adiciona as UTMs aos links do rodape
    function adicionarUTM(link) {
        try {
            const url = obterUrlPermitida(link);

            if (!url) return;

            const texto = obterNomeBotao(link, url);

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

    // Atualiza todos os links elegiveis
    function atualizarLinks() {
        document
            .querySelectorAll("footer a[href]")
            .forEach(adicionarUTM);
    }

    // Registra os cliques no Google Analytics de origem
    function rastrearCliqueFooter(event) {

        if (event.defaultPrevented) return;

        if (!(event.target instanceof Element)) return;

        const link = event.target.closest("footer a[href]");

        if (!link) return;

        try {

            // Garante que o link possui as UTMs
            adicionarUTM(link);

            const url = obterUrlPermitida(link);

            if (!url) return;

            // Preserva a navegacao caso o Analytics esteja indisponivel
            if (typeof window.gtag !== "function") {
                return;
            }

            const nomeBotao = obterNomeBotao(link, url);

            // Parametros do evento personalizado
            const parametros = {

                send_to: GA4_ID,

                button_name: nomeBotao,

                button_id:
                    normalizarTexto(nomeBotao) || "link_footer",

                link_url: url.href,

                link_domain: url.hostname,

                source_domain: window.location.hostname,

                source_page: window.location.pathname,

                utm_source:
                    url.searchParams.get("utm_source") || "",

                utm_medium:
                    url.searchParams.get("utm_medium") || "",

                utm_campaign:
                    url.searchParams.get("utm_campaign") || "",

                utm_content:
                    url.searchParams.get("utm_content") || ""

            };

            const target = (
                link.getAttribute("target") ||
                document.querySelector("base[target]")
                    ?.getAttribute("target") ||
                "_self"
            ).toLowerCase();

            // Identifica navegacao normal na mesma aba
            const mesmaAba =
                event.type === "click" &&
                event.button === 0 &&
                !event.ctrlKey &&
                !event.metaKey &&
                !event.shiftKey &&
                !event.altKey &&
                target === "_self" &&
                !link.hasAttribute("download") &&
                event.cancelable;

            // Preserva a abertura em novas abas
            if (!mesmaAba) {

                window.gtag(
                    "event",
                    "footer_click",
                    parametros
                );

                return;
            }

            // Aguarda brevemente o envio antes de navegar
            event.preventDefault();

            let redirecionado = false;

            function redirecionar() {

                if (redirecionado) return;

                redirecionado = true;

                window.location.assign(url.href);
            }

            // Garante o redirecionamento mesmo se o GA4 falhar
            window.setTimeout(redirecionar, 500);

            window.gtag("event", "footer_click", {

                ...parametros,

                event_callback: redirecionar,

                event_timeout: 500

            });

        } catch (erro) {

            console.warn(
                "Telix Footer Click Tracking:",
                erro
            );
        }
    }

    // Inicializa o rastreamento
    function iniciar() {

        atualizarLinks();

        // Captura os cliques normais
        document.addEventListener(
            "click",
            rastrearCliqueFooter
        );

        // Captura cliques com o botao central do mouse
        document.addEventListener(
            "auxclick",
            function (event) {
                if (event.button === 1) {
                    rastrearCliqueFooter(event);
                }
            }
        );

        // Mantem o rastreamento dos links dinamicos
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