from . import backend
from .permissions import has_permission
from .registry import index_registry

MAX_RESULTS = 10
BATCH_SIZE = 50
MAX_TRIES = 10


def get_valid_content_types():
    return list(index_registry.keys())


def filter_valid_content_types(types):
    if not types:
        return None

    valid_types = get_valid_content_types()
    return [t for t in types if t in valid_types]


def _permission_check(hits, user):
    def check(hit):
        instance = backend.current_backend.get_django_object(hit)
        if instance:
            return has_permission(instance, user)
        return False

    return list(filter(check, hits))


def _autocomplete_sort_key(hit, query):
    text = hit.get("text", "").lower()
    query_lower = query.lower()

    if text.startswith(query_lower):
        prefix_rank = 0
    elif query_lower in text:
        prefix_rank = 1
    else:
        prefix_rank = 2

    return (prefix_rank, len(text), text)


def _sort_autocomplete_results(hits, query):
    return sorted(hits, key=lambda hit: _autocomplete_sort_key(hit, query))


def autocomplete(query, types, user):
    valid_types = filter_valid_content_types(types)
    all_visible = []
    from_ = 0
    tries = 0

    while len(all_visible) < MAX_RESULTS and tries < MAX_TRIES:
        hits, total = backend.current_backend.autocomplete(
            query, valid_types, from_=from_, size=BATCH_SIZE
        )

        visible = _permission_check(hits, user)
        all_visible.extend(visible)

        from_ += BATCH_SIZE
        if from_ >= total:
            break

        tries += 1

    all_visible = _sort_autocomplete_results(all_visible, query)

    return backend.current_backend.serialize(all_visible[:MAX_RESULTS])


def search(query, types, filters, user):
    valid_types = filter_valid_content_types(types)
    all_visible = []
    from_ = 0
    tries = 0

    while len(all_visible) < MAX_RESULTS and tries < MAX_TRIES:
        hits, total = backend.current_backend.search(
            query, valid_types, filters, from_=from_, size=BATCH_SIZE
        )

        visible = _permission_check(hits, user)
        all_visible.extend(visible)

        from_ += BATCH_SIZE
        if from_ >= total:
            break

        tries += 1

    return backend.current_backend.serialize(all_visible[:MAX_RESULTS], search_type="search")
