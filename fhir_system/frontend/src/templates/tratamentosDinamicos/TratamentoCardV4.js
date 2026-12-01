import React from 'react';
import './TratamentosUnificadosV4.css';
const DJANGO_BASE =
    process.env.NODE_ENV === 'development'
        ? 'http://127.0.0.1:8000'
        : '';

const formatarImagem = (valor) => {
    if (!valor) return '';

    if (/^(https?:)?\/\//i.test(valor)) {
        return valor;
    }

    return `${DJANGO_BASE}${valor.startsWith('/') ? '' : '/'}${valor}`;
};

const formatarCusto = (valor) => {
    if (valor === null || valor === undefined || valor === '') {
        return '—';
    }

    const numero = Number(valor);

    if (!Number.isFinite(numero)) return '—';

    return numero.toLocaleString('pt-BR', {
        style: 'currency',
        currency: 'BRL',
    });
};

const formatarParticipantes = (valor) => {
    if (valor == null) return '—';

    return Number(valor).toLocaleString('pt-BR');
};

const formatarEficacia = (eficacia) => {
    if (!eficacia || eficacia.min == null || eficacia.max == null) {
        return '—';
    }

    return `${eficacia.min_str} a ${eficacia.max_str}%`;
};

const formatarPrazo = (tratamento) => {
    const minimo = tratamento.prazo_efeito_min_formatado;
    const maximo = tratamento.prazo_efeito_max_formatado;

    if (!minimo && !maximo) return '—';

    if (minimo === maximo) return minimo;

    return [minimo, maximo].filter(Boolean).join(' a ');
};

function QuadroEficacia({ titulo, dados, icone }) {
    return (
        <div className="v4-card-eficacia">

            <div className="v4-card-eficacia-header">
                {icone && (
                    <img
                        src={formatarImagem(icone)}
                        alt=""
                    />
                )}

                <span>{titulo}</span>
            </div>

            <div className="v4-card-eficacia-linha">
                <strong>Ótimo:</strong>
                <span>
                    {formatarEficacia(dados?.otimo)}
                </span>
            </div>

            <div className="v4-card-eficacia-linha">
                <strong>Bom:</strong>
                <span>
                    {formatarEficacia(dados?.bom)}
                </span>
            </div>

        </div>
    );
}

function IndicadorRigor({ rigor }) {
    return (
        <div className="v4-card-rigor">

            <span className="v4-card-rigor-label">
                Rigor das pesquisas:
            </span>

            <div className="v4-card-rigor-niveis">

                {[1, 2, 3, 4, 5, 6, 7].map(nivel => (
                    <span
                        key={nivel}
                        className={
                            rigor != null && nivel <= Number(rigor)
                                ? 'v4-rigor-nivel preenchido'
                                : 'v4-rigor-nivel'
                        }
                    >
                        {nivel}
                    </span>
                ))}

            </div>

        </div>
    );
}

export default function TratamentoCardV4({
    card,
    detalhesUrl,
    iconeMelhora,
    iconeCrise,
    aplicarDegrade = false,
}) {
    const tratamento = card.tratamento;
    const indicadores = card.indicadores || {};
    const eficacias = card.eficacias || {};

    const tiposTratamento = (
        tratamento.tipo_tratamento || []
    )
        .map(tipo => tipo.nome)
        .filter(Boolean)
        .join(' / ');

    return (
            <article
                className={`v4-tratamento-card${aplicarDegrade ? ' v4-card-fade' : ''}`}
                id={`tratamento-${tratamento.id}`}
                onClick={(event) => {
                    if (event.target.closest('a, button')) return;
                    if (detalhesUrl) {
                        window.location.href = detalhesUrl;
                    }
                }}
            >

            {/* Área superior */}

            <div className="v4-card-superior">

                <div className="v4-card-imagem">

                    {tratamento.imagem && (
                        <img
                            src={formatarImagem(tratamento.imagem)}
                            alt={tratamento.nome}
                            loading="lazy"
                        />
                    )}

                </div>

                <div className="v4-card-informacoes">

                    <h2 className="v4-card-nome">
                        {tratamento.nome}
                    </h2>

                    <div className="v4-card-tipo">
                        {tiposTratamento}
                    </div>

                    {tratamento.principio_ativo && (
                        <div className="v4-card-principio">
                            <strong>Princípio ativo: </strong>
                            {tratamento.principio_ativo}
                        </div>
                    )}

                    <div className="v4-card-descricao">
                        {card.descricao_lista}
                    </div>

                </div>

                {/* Quadros de eficácia */}

                <div className="v4-card-eficacias">

                    <QuadroEficacia
                        titulo="Melhora duradoura"
                        dados={eficacias.melhora_duradoura}
                        icone={iconeMelhora}
                    />

                    <QuadroEficacia
                        titulo="Crises"
                        dados={eficacias.crise}
                        icone={iconeCrise}
                    />

                </div>

            </div>

            {/* Rigor, participantes e prazo */}

            <div className="v4-card-indicadores">

                <IndicadorRigor
                    rigor={indicadores.rigor}
                />

                <div className="v4-card-participantes">
                    <strong>
                        {formatarParticipantes(
                            indicadores.participantes
                        )}
                    </strong>
                    {' Participantes'}
                </div>

                <div className="v4-card-prazo">

                    <span>Prazo para efeito</span>

                    <strong>
                        {formatarPrazo(tratamento)}
                    </strong>

                </div>

            </div>

            {/* Indicadores complementares */}

            <div className="v4-card-metricas">

                <div className="v4-card-metrica">
                    <strong>
                        {indicadores.total_contraindicacoes ?? '—'}
                    </strong>
                    {' Contraindicações'}
                </div>

                <div className="v4-card-metrica">
                    <strong>
                        {indicadores.total_reacoes_adversas ?? '—'}
                    </strong>
                    {' Reações adversas'}
                </div>

                <div className="v4-card-metrica">
                    <strong>
                        {indicadores.risco_reacao_adversa_str ?? '—'}
                    </strong>
                    {' Risco de reação adversa'}
                </div>

                <div className="v4-card-metrica">
                    <strong>
                        {formatarCusto(
                            tratamento.custo_medicamento
                        )}
                    </strong>
                    {' Custo'}
                </div>

            </div>

            {/* Botão de detalhes */}

            <div className="v4-card-acoes">

                {detalhesUrl && (
                    <a
                        href={detalhesUrl}
                        className="v4-card-botao-detalhes"
                    >
                        ver detalhes ›
                    </a>
                )}

            </div>

        </article>
    );
}