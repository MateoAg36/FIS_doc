CREATE TABLE IF NOT EXISTS offer (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    registrations_open INTEGER NOT NULL DEFAULT 0
        CHECK (registrations_open IN (0, 1)),
    member_registration_start TEXT,
    member_registration_end TEXT,
    non_member_registration_start TEXT,
    non_member_registration_end TEXT,
    member_registration_status TEXT NOT NULL DEFAULT 'scheduled'
        CHECK (member_registration_status IN ('scheduled', 'open', 'closed')),
    non_member_registration_status TEXT NOT NULL DEFAULT 'scheduled'
        CHECK (non_member_registration_status IN ('scheduled', 'open', 'closed'))
);

INSERT OR IGNORE INTO offer (id, registrations_open) VALUES (1, 0);

CREATE TABLE IF NOT EXISTS installation (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

INSERT OR IGNORE INTO installation (name) VALUES
    ('Piscina Pequeña'),
    ('Piscina Grande'),
    ('Gimnasio'),
    ('Sala de Actividades 1'),
    ('Sala de Actividades 2'),
    ('Sala de Actividades 3'),
    ('Pista de Pádel 1'),
    ('Pista de Pádel 2'),
    ('Pista de Ténis 1'),
    ('Pista de Ténis 2');

CREATE TABLE IF NOT EXISTS category_installation (
    category TEXT NOT NULL
        CHECK (category IN (
            'Natación',
            'Pilates',
            'Acondicionamiento Físico',
            'Padel',
            'Tenis'
        )),
    installation_id INTEGER NOT NULL,
    PRIMARY KEY (category, installation_id),
    FOREIGN KEY (installation_id) REFERENCES installation (id)
);

INSERT OR IGNORE INTO category_installation (category, installation_id)
SELECT 'Natación', id FROM installation
WHERE name IN ('Piscina Pequeña', 'Piscina Grande');

INSERT OR IGNORE INTO category_installation (category, installation_id)
SELECT category, installation.id
FROM installation
CROSS JOIN (
    SELECT 'Pilates' AS category
    UNION ALL SELECT 'Acondicionamiento Físico'
)
WHERE installation.name IN (
    'Gimnasio',
    'Sala de Actividades 1',
    'Sala de Actividades 2',
    'Sala de Actividades 3'
);

INSERT OR IGNORE INTO category_installation (category, installation_id)
SELECT 'Padel', id FROM installation
WHERE name IN ('Pista de Pádel 1', 'Pista de Pádel 2');

INSERT OR IGNORE INTO category_installation (category, installation_id)
SELECT 'Tenis', id FROM installation
WHERE name IN ('Pista de Ténis 1', 'Pista de Ténis 2');

CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL
        CHECK (category IN (
            'Natación',
            'Pilates',
            'Acondicionamiento Físico',
            'Padel',
            'Tenis'
        )),
    level TEXT NOT NULL
        CHECK (level IN ('Iniciación', 'Medio', 'Avanzado')),
    installation_id INTEGER,
    start_date TEXT,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    available_places INTEGER NOT NULL CHECK (available_places > 0),
    occupied_places INTEGER NOT NULL DEFAULT 0
        CHECK (
            occupied_places >= 0
            AND occupied_places <= available_places
        ),
    member_registration_start TEXT,
    member_registration_end TEXT,
    non_member_registration_start TEXT,
    non_member_registration_end TEXT,
    CHECK (
        start_time GLOB '[01][0-9]:[0-5][0-9]'
        OR start_time GLOB '2[0-3]:[0-5][0-9]'
    ),
    CHECK (
        end_time GLOB '[01][0-9]:[0-5][0-9]'
        OR end_time GLOB '2[0-3]:[0-5][0-9]'
    ),
    CHECK (end_time > start_time),
    FOREIGN KEY (category, installation_id)
        REFERENCES category_installation (category, installation_id)
);

CREATE TABLE IF NOT EXISTS activity_day (
    activity_id INTEGER NOT NULL,
    weekday TEXT NOT NULL
        CHECK (weekday IN (
            'Lunes',
            'Martes',
            'Miércoles',
            'Jueves',
            'Viernes',
            'Sábado',
            'Domingo'
        )),
    PRIMARY KEY (activity_id, weekday),
    FOREIGN KEY (activity_id) REFERENCES activity (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Socios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    dni TEXT NOT NULL UNIQUE,
    numero_socio TEXT UNIQUE,
    direccion TEXT NOT NULL,
    genero TEXT NOT NULL CHECK (genero IN ('m', 'f', 'n'))
);

CREATE TABLE IF NOT EXISTS no_socio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    fecha_nacimiento TEXT NOT NULL,
    genero TEXT NOT NULL,
    direccion TEXT NOT NULL,
    dni TEXT NOT NULL UNIQUE,
    correo TEXT NOT NULL,
    fecha_registro TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (genero IN ('m', 'f', 'n'))
);

CREATE TABLE IF NOT EXISTS inscripcion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    activity_id INTEGER NOT NULL,
    nombre TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    dni TEXT NOT NULL,
    estado TEXT NOT NULL
        CHECK (estado IN ('confirmado', 'lista de espera', 'cancelada')),
    fecha_inscripcion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    es_socio INTEGER NOT NULL DEFAULT 0
        CHECK (es_socio IN (0, 1)),
    FOREIGN KEY (activity_id) REFERENCES activity (id)
);

CREATE TABLE IF NOT EXISTS attendance_session (
    activity_id INTEGER NOT NULL,
    session_date TEXT NOT NULL,
    planned_count INTEGER NOT NULL CHECK (planned_count >= 0),
    installation_id INTEGER,
    PRIMARY KEY (activity_id, session_date),
    FOREIGN KEY (activity_id) REFERENCES activity (id) ON DELETE CASCADE,
    FOREIGN KEY (installation_id) REFERENCES installation (id)
);

CREATE TABLE IF NOT EXISTS attendance_record (
    activity_id INTEGER NOT NULL,
    session_date TEXT NOT NULL,
    registration_id INTEGER NOT NULL,
    attended INTEGER NOT NULL CHECK (attended IN (0, 1)),
    PRIMARY KEY (activity_id, session_date, registration_id),
    FOREIGN KEY (activity_id, session_date)
        REFERENCES attendance_session (activity_id, session_date)
        ON DELETE CASCADE,
    FOREIGN KEY (registration_id) REFERENCES inscripcion (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recibo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inscripcion_id INTEGER NOT NULL UNIQUE,
    importe_centimos INTEGER NOT NULL CHECK (importe_centimos >= 0),
    estado TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('cobrado', 'devuelto', 'pendiente')),
    fecha_emision TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (inscripcion_id) REFERENCES inscripcion (id) ON DELETE CASCADE
);
