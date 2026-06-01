from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.template.loader import render_to_string

import certifi
from elasticsearch import Elasticsearch, NotFoundError
from elasticsearch.helpers import bulk

from lego.apps.search.backend import SearchBackend


class ElasticsearchBackend(SearchBackend):
    name = "elasticsearch"

    connection = None

    def set_up(self):
        host = getattr(settings, "ELASTICSEARCH", None)
        if host:
            self.connection = Elasticsearch(
                settings.ELASTICSEARCH, ca_certs=certifi.where()
            )

    def _index_name(self):
        """
        Return the index target for our queries. We may add more arguments and return different
        indexes based on content_type at a later stage. We need to rewrite the migrate_search and
        rebuild_index management commands when we do this, these commands uses the backend directly.
        """
        return settings.SEARCH_INDEX

    def _bulk(self, actions):
        """
        Execute many operations using the bulk interface.
        """
        return bulk(self.connection, actions, stats_only=True)

    def _index(self, content_type, pk, data):
        """
        Shortcut to index a instance.
        """
        action = {
            "_op_type": "index",
            "_index": self._index_name(),
            "_id": f"{content_type}-{pk}",
            "_type": "document",
            "id_": pk,
            "type_": content_type,
        }
        data.update(action)
        return data

    def _remove(self, content_type, pk):
        """
        Shortcut to create a item removal operation.
        """
        action = {
            "_op_type": "delete",
            "_index": self._index_name(),
            "_id": f"{content_type}-{pk}",
            "_type": "document",
        }
        return action

    def _clear(self):
        """
        We do a index deletion and creation when we clean a index.
        """
        try:
            self.connection.indices.delete(settings.SEARCH_INDEX)
        except NotFoundError:
            pass
        self.connection.indices.create(settings.SEARCH_INDEX)

    def _search(self, payload):
        return self.connection.search(
            settings.SEARCH_INDEX, doc_type="document", body=payload
        )

    def _refresh_template(self, template_name="lego-search"):
        context = {"index": self._index_name()}
        template = render_to_string("search/elasticsearch/index_template.json", context)
        try:
            self.connection.indices.delete_template(template_name)
        except NotFoundError:
            pass
        return self.connection.indices.put_template(template_name, template)

    def _format_autocomplete(self, content_type, autocomplete_value):
        """
        We use this function to map autocomplete values into a format that elasticsearch
        understands. We use this at index-time.
        """
        if autocomplete_value:
            return {
                "autocomplete": {
                    "input": autocomplete_value,
                    "contexts": {"content_type": content_type},
                }
            }

    def migrate(self):
        """
        The only migration we need is to upload a index template. This is used by ES when the
        index is created.
        """
        self._refresh_template()

    def update_many(self, tuple_list):
        def create_operation(data_tuple):
            content_type, pk, data = data_tuple
            data_fields = {}

            # Add fields to the operation payload
            data_fields.update(data.get("fields", {}))

            # Add autocomplete to the operation if it exists
            autocomplete = self._format_autocomplete(
                content_type, data.pop("autocomplete")
            )
            if autocomplete:
                data_fields.update(autocomplete)

            # Add filter fields
            filter_fields = data.get("filters", {})
            data_fields.update({f"{k}_filter": v for k, v in filter_fields.items()})

            return self._index(content_type, pk, data_fields)

        return self._bulk(map(create_operation, tuple_list))

    def remove_many(self, tuple_list):
        def create_operation(data_tuple):
            content_type, pk = data_tuple
            return self._remove(content_type, pk)

        return self._bulk(map(create_operation, tuple_list))

    def clear(self):
        self._clear()

    def search(self, query, content_types=None, filters=None, from_=0, size=50):
        filter_clauses = []

        if content_types:
            filter_clauses.append({"terms": {"type_": content_types}})

        if filters:
            filter_clauses.extend(
                [{"terms": {f"{k}_filter": v}} for k, v in filters.items()]
            )

        if not filter_clauses:
            search_query = {
                "from": from_,
                "size": size,
                "query": {
                    "multi_match": {"query": query, "operator": "and", "fields": "*"}
                }
            }
        else:
            search_query = {
                "from": from_,
                "size": size,
                "query": {
                    "bool": {
                        "must": {
                            "multi_match": {
                                "query": query,
                                "operator": "and",
                                "fields": "*",
                            }
                        },
                        "filter": filter_clauses,
                    }
                }
            }

        result = self._search(search_query)

        def parse_result(hit):
            source = hit["_source"]
            search_index = self.get_search_index(source["type_"])
            if search_index:
                result_fields = [
                    field
                    for field in search_index.get_result_fields()
                    if field in source.keys()
                ]
                result = {field: source[field] for field in result_fields}
                result.update({"id": source["id_"], "content_type": source["type_"]})
                return result

        hits = list(
            filter(
                lambda hit: hit is not None, map(parse_result, result["hits"]["hits"])
            )
        )
        total = result["hits"]["total"]["value"]
        return hits, total

    def autocomplete(self, query, content_types=None, from_=0, size=50):
        filter_clauses = []

        if content_types:
            filter_clauses.append({"terms": {"type_": content_types}})

        autocomplete_query = {
            "from": from_,
            "size": size,
            "query": {
                "bool": {
                    "must": {
                        "match_phrase_prefix": {
                            "autocomplete.input": {
                                "query": query,
                                "analyzer": "standard",
                                "slop": 0,
                                "max_expansions": 50,
                            }
                        }
                    },
                    "filter": filter_clauses,
                }
            },
            "sort": [{"_score": {"order": "desc"}}],
        }

        result = self._search(autocomplete_query)
        query_lower = query.lower()

        def parse_result(hit):
            source = hit["_source"]
            search_index = self.get_search_index(source["type_"])
            if search_index:
                result_fields = [
                    field
                    for field in search_index.get_autocomplete_result_fields()
                    if field in source.keys()
                ]
                result = {field: source[field] for field in result_fields}

                autocomplete_input = source.get("autocomplete", {}).get("input", [])
                if isinstance(autocomplete_input, str):
                    autocomplete_input = [autocomplete_input]

                matched_text = ""
                for input_str in autocomplete_input:
                    if input_str and input_str.lower().startswith(query_lower):
                        matched_text = input_str
                        break
                if not matched_text and autocomplete_input:
                    matched_text = autocomplete_input[0]

                result.update(
                    {
                        "id": source["id_"],
                        "content_type": source["type_"],
                        "text": matched_text,
                    }
                )
                return result

        hits = list(
            filter(
                lambda hit: hit is not None,
                map(parse_result, result["hits"]["hits"]),
            )
        )
        total = result["hits"]["total"]["value"]
        return hits, total

    def serialize(self, objects, **kwargs):
        return objects

    def get_django_object(self, el):
        from lego.utils.content_types import string_to_model_cls

        model = string_to_model_cls(el["content_type"])

        try:
            instance = model.objects.get(pk=el["id"])
            return instance
        except ObjectDoesNotExist:
            return None
