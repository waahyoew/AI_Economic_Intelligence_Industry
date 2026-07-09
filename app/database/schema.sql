-- ============================================================
-- Economic Intelligence Platform — MySQL Schema
-- Charset: utf8mb4 (full Unicode, emoji support)
-- Engine: InnoDB
-- ============================================================

CREATE DATABASE IF NOT EXISTS economic_intelligence
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE economic_intelligence;

-- ── articles ─────────────────────────────────────────────────────────────────
-- Tabel utama: menyimpan semua artikel berita yang sudah di-scrape.
-- url_hash (SHA256 dari URL) digunakan untuk deduplication yang cepat.
CREATE TABLE IF NOT EXISTS articles (
    id              BIGINT          NOT NULL AUTO_INCREMENT,
    title           VARCHAR(500)    NOT NULL,
    content         MEDIUMTEXT      NOT NULL,
    content_clean   MEDIUMTEXT      NULL,
    source          VARCHAR(100)    NOT NULL,
    url             VARCHAR(2048)   NOT NULL,
    url_hash        VARCHAR(64)     NOT NULL COMMENT 'SHA256 hash of URL for fast dedup',
    author          VARCHAR(200)    NULL,
    language        VARCHAR(10)     NOT NULL DEFAULT 'id',
    credibility_score FLOAT         NOT NULL DEFAULT 0.7,
    published_date  DATETIME        NULL,
    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_processed    TINYINT(1)      NOT NULL DEFAULT 0,

    PRIMARY KEY (id),
    UNIQUE KEY uk_articles_url_hash (url_hash),
    INDEX ix_articles_source (source),
    INDEX ix_articles_published_date (published_date),
    INDEX ix_articles_is_processed (is_processed),
    INDEX ix_articles_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- ── analysis ─────────────────────────────────────────────────────────────────
-- Hasil NLP per artikel: topik ekonomi, sentimen, ringkasan, keywords.
-- One-to-one dengan articles (satu artikel → satu record analysis).
CREATE TABLE IF NOT EXISTS analysis (
    id                  BIGINT      NOT NULL AUTO_INCREMENT,
    article_id          BIGINT      NOT NULL,
    topic               VARCHAR(50) NOT NULL DEFAULT 'unknown'
        COMMENT 'kebijakan_moneter | inflasi | nilai_tukar | dll',
    topic_confidence    FLOAT       NOT NULL DEFAULT 0.0,
    topic_method        VARCHAR(20) NOT NULL DEFAULT 'zero_shot'
        COMMENT 'supervised | zero_shot | llm',
    sentiment           VARCHAR(20) NOT NULL DEFAULT 'neutral'
        COMMENT 'positive | negative | neutral',
    sentiment_score     FLOAT       NOT NULL DEFAULT 0.0,
    summary             TEXT        NULL,
    keywords_json       TEXT        NULL COMMENT 'JSON array of keywords',
    embedding_stored    TINYINT(1)  NOT NULL DEFAULT 0,
    created_at          DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    UNIQUE KEY uk_analysis_article_id (article_id),
    INDEX ix_analysis_topic (topic),
    INDEX ix_analysis_sentiment (sentiment),
    INDEX ix_analysis_created_at (created_at),
    CONSTRAINT fk_analysis_article
        FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- ── industry_impact ───────────────────────────────────────────────────────────
-- Dampak terhadap industri: satu analysis bisa berdampak ke banyak industri.
-- One analysis → many industry_impact records.
CREATE TABLE IF NOT EXISTS industry_impact (
    id                  BIGINT      NOT NULL AUTO_INCREMENT,
    analysis_id         BIGINT      NOT NULL,
    industry            VARCHAR(100) NOT NULL
        COMMENT 'banking | fintech | mining | dll (lihat constants.py)',
    impact_level        VARCHAR(20) NOT NULL DEFAULT 'medium'
        COMMENT 'high | medium | low | mixed',
    impact_description  TEXT        NULL,
    risk                TEXT        NULL,
    opportunity         TEXT        NULL,
    recommendation      TEXT        NULL,
    impact_score        FLOAT       NOT NULL DEFAULT 0.5
        COMMENT '0.0 (no impact) to 1.0 (critical impact)',
    is_llm_generated    TINYINT(1)  NOT NULL DEFAULT 0,
    created_at          DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    INDEX ix_industry_impact_analysis_id (analysis_id),
    INDEX ix_industry_impact_industry (industry),
    INDEX ix_industry_impact_level (impact_level),
    INDEX ix_industry_impact_created_at (created_at),
    CONSTRAINT fk_industry_impact_analysis
        FOREIGN KEY (analysis_id) REFERENCES analysis(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- ── chat_history ──────────────────────────────────────────────────────────────
-- Log percakapan chatbot RAG. session_id mengelompokkan multi-turn conversations.
CREATE TABLE IF NOT EXISTS chat_history (
    id                      BIGINT      NOT NULL AUTO_INCREMENT,
    session_id              VARCHAR(64) NOT NULL,
    question                TEXT        NOT NULL,
    answer                  MEDIUMTEXT  NOT NULL,
    source_article_ids_json TEXT        NULL COMMENT 'JSON array of article IDs used as context',
    model_used              VARCHAR(100) NULL,
    response_time_ms        INT         NULL,
    created_at              DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (id),
    INDEX ix_chat_history_session_id (session_id),
    INDEX ix_chat_history_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- ── Views (opsional, untuk analytics) ────────────────────────────────────────
CREATE OR REPLACE VIEW v_article_analysis AS
SELECT
    a.id,
    a.title,
    a.source,
    a.published_date,
    a.credibility_score,
    n.topic,
    n.topic_confidence,
    n.sentiment,
    n.sentiment_score,
    n.summary,
    n.keywords_json,
    a.url
FROM articles a
LEFT JOIN analysis n ON a.id = n.article_id;


CREATE OR REPLACE VIEW v_industry_dashboard AS
SELECT
    ii.industry,
    COUNT(DISTINCT ii.analysis_id) AS total_impacts,
    SUM(CASE WHEN n.sentiment = 'positive' THEN 1 ELSE 0 END) AS positive_count,
    SUM(CASE WHEN n.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count,
    SUM(CASE WHEN n.sentiment = 'neutral' THEN 1 ELSE 0 END)  AS neutral_count,
    AVG(ii.impact_score) AS avg_impact_score,
    MAX(a.published_date) AS latest_news_date
FROM industry_impact ii
JOIN analysis n ON ii.analysis_id = n.id
JOIN articles a ON n.article_id = a.id
WHERE a.published_date >= DATE_SUB(NOW(), INTERVAL 7 DAY)
GROUP BY ii.industry;