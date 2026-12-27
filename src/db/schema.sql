PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS empresas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    segmento TEXT NOT NULL,
    margem_alvo_pct REAL NOT NULL CHECK (margem_alvo_pct > 0 AND margem_alvo_pct < 100),
    capacidade_eventos_dia INTEGER NOT NULL CHECK (capacidade_eventos_dia > 0)
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_completo TEXT NOT NULL CHECK (length(trim(nome_completo)) > 0),
    telefone_normalizado TEXT NOT NULL UNIQUE CHECK (length(telefone_normalizado) >= 10),
    email_normalizado TEXT NOT NULL CHECK (instr(email_normalizado, '@') > 1),
    cidade TEXT NOT NULL CHECK (length(trim(cidade)) > 0),
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL,
    empresa_id INTEGER NOT NULL,
    canal_origem TEXT NOT NULL CHECK (canal_origem IN ('Instagram', 'Indicacao', 'Google', 'WhatsApp')),
    tipo_evento TEXT NOT NULL CHECK (tipo_evento IN ('Casamento', 'Debutante')),
    data_prevista_evento TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Novo', 'Qualificado', 'Orcado', 'Ganho', 'Perdido')),
    motivo_perda TEXT,
    tempo_primeira_resposta_min INTEGER NOT NULL CHECK (tempo_primeira_resposta_min >= 0),
    criado_em TEXT NOT NULL,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE RESTRICT,
    FOREIGN KEY (empresa_id) REFERENCES empresas (id) ON DELETE RESTRICT,
    CHECK (
        (status = 'Perdido' AND motivo_perda IS NOT NULL AND length(trim(motivo_perda)) > 0)
        OR (status != 'Perdido' AND motivo_perda IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS eventos_contratos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER NOT NULL UNIQUE,
    cliente_id INTEGER NOT NULL,
    empresa_id INTEGER NOT NULL,
    pacote TEXT NOT NULL CHECK (pacote IN ('Essencial', 'Completo', 'Premium')),
    data_evento TEXT NOT NULL,
    valor_bruto REAL NOT NULL CHECK (valor_bruto > 0),
    desconto_pct REAL NOT NULL CHECK (desconto_pct >= 0 AND desconto_pct <= 25),
    valor_liquido REAL NOT NULL CHECK (valor_liquido > 0),
    custo_direto_estimado REAL NOT NULL CHECK (custo_direto_estimado >= 0),
    status_contrato TEXT NOT NULL CHECK (status_contrato IN ('Pendente', 'Confirmado', 'Realizado', 'Cancelado')),
    eh_cross_sell INTEGER NOT NULL DEFAULT 0 CHECK (eh_cross_sell IN (0, 1)),
    fechado_em TEXT NOT NULL,
    FOREIGN KEY (lead_id) REFERENCES leads (id) ON DELETE RESTRICT,
    FOREIGN KEY (cliente_id) REFERENCES clientes (id) ON DELETE RESTRICT,
    FOREIGN KEY (empresa_id) REFERENCES empresas (id) ON DELETE RESTRICT,
    CHECK (abs(valor_liquido - round(valor_bruto * (1.0 - desconto_pct / 100.0), 2)) < 0.02)
);

CREATE TABLE IF NOT EXISTS agenda_equipe (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa_id INTEGER NOT NULL,
    evento_id INTEGER NOT NULL,
    nome_equipe TEXT NOT NULL CHECK (nome_equipe IN ('Equipe A', 'Equipe B')),
    data_reservada TEXT NOT NULL,
    status_reserva TEXT NOT NULL CHECK (status_reserva IN ('Bloqueado', 'Confirmado', 'Liberado')),
    FOREIGN KEY (empresa_id) REFERENCES empresas (id) ON DELETE RESTRICT,
    FOREIGN KEY (evento_id) REFERENCES eventos_contratos (id) ON DELETE CASCADE
);

-- Previne choque de agenda (double-booking) para a mesma equipe na mesma data confirmada
CREATE UNIQUE INDEX IF NOT EXISTS idx_agenda_sem_choque
    ON agenda_equipe (empresa_id, nome_equipe, data_reservada)
    WHERE status_reserva = 'Confirmado';

CREATE TABLE IF NOT EXISTS movimentacoes_financeiras (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evento_id INTEGER NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('Receita', 'Custo')),
    categoria TEXT NOT NULL CHECK (categoria IN ('Sinal', 'Parcela', 'Cache', 'Transporte', 'Edicao', 'Ads')),
    valor REAL NOT NULL CHECK (valor > 0),
    data_vencimento TEXT NOT NULL,
    data_pagamento TEXT,
    status_pagamento TEXT NOT NULL CHECK (status_pagamento IN ('Previsto', 'Pago', 'Atrasado', 'Cancelado')),
    FOREIGN KEY (evento_id) REFERENCES eventos_contratos (id) ON DELETE CASCADE,
    CHECK (
        (data_pagamento IS NULL AND status_pagamento != 'Pago')
        OR (data_pagamento IS NOT NULL AND status_pagamento = 'Pago')
    )
);

-- Índices analíticos auxiliares
CREATE INDEX IF NOT EXISTS idx_leads_empresa_status
    ON leads (empresa_id, status);

CREATE INDEX IF NOT EXISTS idx_contratos_cliente_data
    ON eventos_contratos (cliente_id, data_evento);

CREATE INDEX IF NOT EXISTS idx_mov_evento_tipo_status
    ON movimentacoes_financeiras (evento_id, tipo, status_pagamento);
