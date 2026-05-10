import time
from db import get_connection

_NAME_OVERRIDES = {"audiobooks": "Livres Audio", "series": "Séries"}

def _build_library_map():
    conn = get_connection()
    if not conn:
        return {}
    c = conn.cursor()
    try:
        c.execute("""
            SELECT DISTINCT f.Id AS FolderId,
                    COALESCE(c.Name, f.Name) AS DisplayName
            FROM BaseItems f
            LEFT JOIN BaseItems c
                ON c.Type LIKE '%CollectionFolder'
               AND LOWER(c.Name) = LOWER(f.Name)
            WHERE f.Type LIKE '%Folder'
              AND f.Type NOT LIKE '%CollectionFolder'
              AND f.Id IN (
                  SELECT DISTINCT TopParentId
                  FROM BaseItems
                  WHERE TopParentId IS NOT NULL AND TopParentId != ''
              )
        """)
        return {r["FolderId"]: _NAME_OVERRIDES.get(r["DisplayName"].lower(), r["DisplayName"]) for r in c.fetchall()}
    except Exception:
        return {}

LIBRARY_MAP = _build_library_map()

def _build_slug_to_id():
    conn = get_connection()
    if not conn:
        return {}
    c = conn.cursor()
    try:
        c.execute("""
            SELECT DISTINCT f.Name AS Slug, f.Id AS FolderId
            FROM BaseItems f
            WHERE f.Type LIKE '%Folder'
              AND f.Type NOT LIKE '%CollectionFolder'
              AND f.Id IN (
                  SELECT DISTINCT TopParentId
                  FROM BaseItems
                  WHERE TopParentId IS NOT NULL AND TopParentId != ''
              )
        """)
        return {r["Slug"].lower(): r["FolderId"] for r in c.fetchall()}
    except Exception:
        return {}

LIBRARY_SLUG_TO_ID = _build_slug_to_id()

def get_library_name(top_parent_id):
    return LIBRARY_MAP.get(top_parent_id, "")

TYPE_LABELS = {
    "MediaBrowser.Controller.Entities.Movies.Movie": "Film",
    "MediaBrowser.Controller.Entities.TV.Series": "Série",
    "MediaBrowser.Controller.Entities.TV.Episode": "Épisode",
    "MediaBrowser.Controller.Entities.TV.Season": "Saison",
    "MediaBrowser.Controller.Entities.Movies.BoxSet": "Collection",
    "MediaBrowser.Controller.Entities.Audio.MusicAlbum": "Album",
    "MediaBrowser.Controller.Entities.Audio.Audio": "Audio",
    "MediaBrowser.Controller.Entities.TV.MusicVideo": "Clip",
    "MediaBrowser.Controller.Entities.Book": "Livre",
    "MediaBrowser.Controller.Entities.Photo": "Photo",
    "MediaBrowser.Controller.Entities.PhotoAlbum": "Album photo",
    "MediaBrowser.Controller.Entities.Person": "Personne",
    "MediaBrowser.Controller.Entities.Game": "Jeu",
    "MediaBrowser.Controller.Entities.Trailer": "Bande-annonce",
}

def _simplify_type(raw_type):
    return TYPE_LABELS.get(raw_type, raw_type.split(".")[-1] if "." in raw_type else raw_type)

_cache = {}
_CACHE_TTL = 30

def _cached(key_builder):
    def deco(func):
        def wrapper(*args):
            ck = key_builder(*args)
            now = time.time()
            if ck in _cache and _cache[ck][1] > now:
                return _cache[ck][0]
            result = func(*args)
            _cache[ck] = (result, now + _CACHE_TTL)
            return result
        return wrapper
    return deco

def _run(cursor, sql, params=None):
    try:
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        return cursor.fetchall()
    except Exception as e:
        print(f"Query error: {e}")
        return []

@_cached(lambda uid, tpid: f"series:{uid}:{tpid or 'all'}")
def get_series_with_watched(user_id, top_parent_id=None):
    conn = get_connection()
    if not conn:
        return []
    c = conn.cursor()
    sql = """
        SELECT s.Id, s.Name, s.ProductionYear, s.TopParentId, COUNT(DISTINCT e.Id) as watched_count
        FROM BaseItems s
        JOIN BaseItems e ON e.SeriesId = s.Id
        JOIN UserData ud ON ud.ItemId = e.Id
        WHERE ud.UserId = ? AND ud.Played = 1
          AND s.Type LIKE '%Series%'
          AND e.IsFolder = 0 AND e.Type LIKE '%Episode%'
    """
    params = [user_id]
    if top_parent_id:
        sql += " AND s.TopParentId = ?"
        params.append(top_parent_id)
    sql += " GROUP BY s.Id ORDER BY UPPER(s.Name)"
    rows = _run(c, sql, params)
    results = [dict(r) for r in rows]
    for r in results:
        r["LibraryName"] = get_library_name(r.get("TopParentId"))
    return results

@_cached(lambda uid, sid: f"seasons:{uid}:{sid}")
def get_seasons_with_watched(user_id, series_id):
    conn = get_connection()
    if not conn:
        return []
    c = conn.cursor()
    rows = _run(c, """
        SELECT sea.Id, sea.Name, sea.IndexNumber, COUNT(DISTINCT e.Id) as watched_count
        FROM BaseItems sea
        JOIN BaseItems e ON e.SeasonId = sea.Id
        JOIN UserData ud ON ud.ItemId = e.Id
        WHERE ud.UserId = ? AND ud.Played = 1
          AND sea.SeriesId = ?
          AND e.IsFolder = 0 AND e.Type LIKE '%Episode%'
        GROUP BY sea.Id
        ORDER BY sea.IndexNumber
    """, (user_id, series_id))
    return [dict(r) for r in rows]

@_cached(lambda uid, sid: f"episodes:{uid}:{sid}")
def get_episodes_in_season(user_id, season_id):
    conn = get_connection()
    if not conn:
        return []
    c = conn.cursor()
    rows = _run(c, """
        SELECT b.Id, b.Name, b.IndexNumber, b.ProductionYear
        FROM UserData ud
        JOIN BaseItems b ON b.Id = ud.ItemId
        WHERE ud.UserId = ? AND ud.Played = 1
          AND b.SeasonId = ? AND b.IsFolder = 0 AND b.Type LIKE '%Episode%'
        GROUP BY b.Id
        ORDER BY b.IndexNumber
    """, (user_id, season_id))
    return [dict(r) for r in rows]


@_cached(lambda uid: f"movies:{uid}")
def get_movies_watched(user_id):
    conn = get_connection()
    if not conn:
        return []
    c = conn.cursor()
    rows = _run(c, """
        SELECT b.Id, b.Name, b.Type, b.ProductionYear
        FROM UserData ud
        JOIN BaseItems b ON b.Id = ud.ItemId
        WHERE ud.UserId = ? AND ud.Played = 1
          AND b.IsFolder = 0 AND b.Type LIKE '%Movie%'
        GROUP BY b.Id
        ORDER BY UPPER(b.Name)
    """, (user_id,))
    result = []
    for r in rows:
        item = dict(r)
        item["TypeLabel"] = _simplify_type(r["Type"])
        result.append(item)
    return result

@_cached(lambda uid: f"fav:{uid}")
def get_favorites(user_id):
    conn = get_connection()
    if not conn:
        return []
    c = conn.cursor()
    rows = _run(c, """
        SELECT b.Id, b.Name, b.Type, b.SeriesName, b.ProductionYear, b.TopParentId
        FROM UserData ud
        JOIN BaseItems b ON b.Id = ud.ItemId
        WHERE ud.UserId = ? AND ud.IsFavorite = 1
          AND b.Type NOT LIKE '%PLACEHOLDER%'
        GROUP BY b.Id
        ORDER BY UPPER(b.Name)
    """, (user_id,))
    result = []
    for r in rows:
        item = dict(r)
        item["TypeLabel"] = _simplify_type(r["Type"])
        item["LibraryName"] = get_library_name(item.get("TopParentId"))
        result.append(item)
    return result
