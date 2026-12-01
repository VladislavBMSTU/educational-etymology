
import sqlite3
from pathlib import Path

# Use the compact database for the online demonstration.
DB_PATH = (
        Path(__file__).resolve().parent
        / "etymology_demo.db"
)


def connect_db():
    return sqlite3.connect(DB_PATH)


def search_word(word):
    connection = connect_db()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT
                term_id,
                lang,
                term,
                reltype,
                related_term_id,
                related_lang,
                related_term,
                position,
                group_tag,
                parent_tag,
                parent_position
            FROM etymology
            WHERE lower(term) = lower(?)
              AND lower(lang) IN ('en', 'english')
        """, (word.strip(),))

        return cursor.fetchall()

    finally:
        connection.close()


def search_by_term_id(term_id):
    connection = connect_db()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT
                term_id,
                lang,
                term,
                reltype,
                related_term_id,
                related_lang,
                related_term,
                position,
                group_tag,
                parent_tag,
                parent_position
            FROM etymology
            WHERE term_id = ?
        """, (term_id,))

        return cursor.fetchall()

    finally:
        connection.close()


def search_additional_relations(word):
    connection = connect_db()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT
                reltype,
                related_term,
                related_lang
            FROM etymology
            WHERE lower(term) = lower(?)
              AND lower(lang) IN ('en', 'english')
              AND reltype IN (
                  'cognate_of',
                  'etymologically_related_to',
                  'has_root',
                  'abbreviation_of'
              )
            ORDER BY reltype, related_term
            LIMIT 200
        """, (word.strip(),))

        return cursor.fetchall()

    finally:
        connection.close()
