CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT now()
);

CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    user_content TEXT,
    reasoning_content TEXT,
    assistant_content TEXT,
    created_at TIMESTAMP DEFAULT now()
);

CREATE INDEX idx_messages_conv_time ON messages (conversation_id, created_at);