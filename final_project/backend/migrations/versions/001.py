from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in """
    CREATE TABLE chats (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(), title text NOT NULL DEFAULT 'Новый чат',
        updated_at timestamptz NOT NULL DEFAULT now(), created_at timestamptz DEFAULT now()
    );
    CREATE TABLE messages (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(), chat_id uuid NOT NULL REFERENCES chats ON DELETE CASCADE,
        role text NOT NULL, content text NOT NULL DEFAULT '', status text NOT NULL DEFAULT 'done',
        model text, usage jsonb, created_at timestamptz DEFAULT clock_timestamp()
    );
    CREATE INDEX history ON messages(chat_id, created_at);
    CREATE TABLE documents (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(), chat_id uuid NOT NULL REFERENCES chats ON DELETE CASCADE,
        filename text NOT NULL, sha text NOT NULL, status text DEFAULT 'uploaded',
        progress int DEFAULT 0, note text DEFAULT '', UNIQUE(chat_id,sha)
    );
    CREATE TABLE document_jobs (
        document_id uuid PRIMARY KEY REFERENCES documents ON DELETE CASCADE,
        attempts int DEFAULT 0, available_at timestamptz DEFAULT now()
    );
    CREATE TABLE message_sources (
        message_id uuid REFERENCES messages ON DELETE CASCADE,
        document_id uuid REFERENCES documents ON DELETE CASCADE,
        page int, num int, PRIMARY KEY(message_id,num)
    );
    CREATE TABLE tool_calls (
        id bigserial PRIMARY KEY, message_id uuid REFERENCES messages ON DELETE CASCADE,
        query text, hits int
    )
    """.strip().split(";"):
        op.execute(statement.strip())


def downgrade():
    op.execute(
        "DROP TABLE tool_calls,message_sources,document_jobs,documents,messages,chats"
    )
