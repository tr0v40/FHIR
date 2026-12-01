const MAPA_BENEFICIOS_V4 = {
    "reducao-temporaria-dos-sintomas": {
        grupo: "crise",
        nivel: "bom",
    },
    "eliminacao-temporaria-dos-sintomas": {
        grupo: "crise",
        nivel: "otimo",
    },
    "reducao-persistente-dos-sintomas": {
        grupo: "melhora_duradoura",
        nivel: "bom",
    },
    "eliminacao-persistente-dos-sintomas": {
        grupo: "melhora_duradoura",
        nivel: "otimo",
    },
};

export function consolidarTratamentosV4(segmentos = []) {
    const tratamentos = new Map();

    for (const segmento of segmentos) {
        const classificacao =
            MAPA_BENEFICIOS_V4[segmento.slug];

        if (!classificacao) continue;

        const { grupo, nivel } = classificacao;

        for (const item of segmento.itens || []) {
            const tratamento = item.tratamento;
            const id = tratamento?.id;

            if (id == null) continue;

            if (!tratamentos.has(id)) {
                tratamentos.set(id, {
                    id,
                    tratamento,

                    descricao_lista:
                        item.descricao_lista ||
                        tratamento.descricao_lista ||
                        tratamento.descricao ||
                        "",

                    indicadores: item.indicadores || {},

                    eficacias: {
                        melhora_duradoura: {
                            otimo: null,
                            bom: null,
                        },
                        crise: {
                            otimo: null,
                            bom: null,
                        },
                    },
                });
            }

            const card = tratamentos.get(id);

            card.eficacias[grupo][nivel] = {
                min: item.min,
                max: item.max,
                min_str: item.min_str,
                max_str: item.max_str,
                beneficio_slug: segmento.slug,
            };
        }
    }

    return Array.from(tratamentos.values());
}