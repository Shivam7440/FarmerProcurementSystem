from urllib.parse import urlencode

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            'count': self.page.paginator.count,
            'next': self.get_next_link(),
            'previous': self.get_previous_link(),
            'results': data,
        })


def _parse_page_params(request, default_page_size=20, max_page_size=100):
    try:
        page = max(1, int(request.query_params.get('page', 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(request.query_params.get('page_size', default_page_size))
        page_size = max(1, min(page_size, max_page_size))
    except (TypeError, ValueError):
        page_size = default_page_size
    return page, page_size


def _page_url(request, page_num, page_size):
    params = request.query_params.copy()
    params['page'] = str(page_num)
    if 'page_size' in request.query_params:
        params['page_size'] = str(page_size)
    base_url = request.build_absolute_uri(request.path)
    return f'{base_url}?{urlencode(params, doseq=True)}'


def build_paginated_payload(request, total_count, results, page, page_size):
    has_next = (page * page_size) < total_count
    has_prev = page > 1 and total_count > 0
    return {
        'count': total_count,
        'next': _page_url(request, page + 1, page_size) if has_next else None,
        'previous': _page_url(request, page - 1, page_size) if has_prev else None,
        'results': results,
    }


def paginate_mongo(collection, query, sort_spec, request, serialize_many_fn):
    page, page_size = _parse_page_params(request)
    total = collection.count_documents(query)
    skip = (page - 1) * page_size
    docs = list(collection.find(query).sort(sort_spec).skip(skip).limit(page_size))
    serialized = serialize_many_fn(docs)
    return Response(build_paginated_payload(request, total, serialized, page, page_size))


def paginate_items(items, request):
    page, page_size = _parse_page_params(request)
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return Response(build_paginated_payload(request, total, items[start:end], page, page_size))
