CREATE TABLE IF NOT EXISTS stayrank_searches (
    search_id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    query text NOT NULL,
    city text,
    mode text NOT NULL,
    filters jsonb NOT NULL,
    retrieval_ms double precision NOT NULL
);

-- An impression means returned by the server, not necessarily seen on screen.
CREATE TABLE IF NOT EXISTS stayrank_impressions (
    search_id uuid REFERENCES stayrank_searches ON DELETE CASCADE,
    listing_id bigint NOT NULL,
    position smallint NOT NULL CHECK (position BETWEEN 1 AND 10),
    keyword_rank smallint,
    semantic_rank smallint,
    hybrid_rank smallint,
    PRIMARY KEY (search_id, listing_id),
    UNIQUE (search_id, position)
);

-- One first click per result, even when requests are retried.
CREATE TABLE IF NOT EXISTS stayrank_clicks (
    search_id uuid,
    listing_id bigint,
    clicked_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (search_id, listing_id),
    FOREIGN KEY (search_id, listing_id)
        REFERENCES stayrank_impressions ON DELETE CASCADE
);
