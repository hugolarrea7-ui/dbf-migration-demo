-- Target schema for the migrated data.
-- Written with portable column types so it can be adapted to SQL Server,
-- MySQL or PostgreSQL with minimal changes (e.g. NVARCHAR/NTEXT on SQL Server).
-- Foreign keys are intentionally NOT enforced: the legacy data contains orphan
-- invoices, which are preserved and reported instead of being silently deleted.

CREATE TABLE customers (
    cust_id   VARCHAR(6)   NOT NULL PRIMARY KEY,
    name      VARCHAR(40)  NOT NULL,
    city      VARCHAR(20),
    phone     VARCHAR(15),
    since     DATE,                 -- NULL when the legacy date was empty
    notes     TEXT,                 -- legacy MEMO field (.FPT)
    dq_flag   VARCHAR(40)           -- data-quality flag added during migration
);

CREATE TABLE products (
    code      VARCHAR(8)   NOT NULL PRIMARY KEY,
    descr     VARCHAR(40)  NOT NULL,
    price     DECIMAL(10,2) NOT NULL,
    stock     INTEGER      NOT NULL,
    dq_flag   VARCHAR(40)
);

CREATE TABLE invoices (
    inv_no    VARCHAR(8)   NOT NULL PRIMARY KEY,
    cust_id   VARCHAR(6)   NOT NULL,
    inv_date  DATE,                 -- NULL when the legacy date was empty
    total     DECIMAL(12,2) NOT NULL,
    paid      BOOLEAN      NOT NULL,
    dq_flag   VARCHAR(40)
);

CREATE INDEX ix_invoices_cust ON invoices (cust_id);

-- Handy view for the client: invoices whose customer does not exist.
CREATE VIEW v_orphan_invoices AS
SELECT i.*
FROM invoices i
LEFT JOIN customers c ON c.cust_id = i.cust_id
WHERE c.cust_id IS NULL;
