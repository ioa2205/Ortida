from django.core.exceptions import ValidationError
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .graph import graph_data
from .presentation import present_revision
from .query import ExplorerQuery, paginate, query_metadata, query_records
from .services import public_revisions


@extend_schema(operation_id="v1_assertions_list", parameters=[OpenApiParameter("q", str), OpenApiParameter("focus", str), OpenApiParameter("dataset_version", str)], responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def assertions(request):
    try:
        query = ExplorerQuery.parse(request.query_params)
        records = query_records(query)
        page, cursor = paginate(records, query)
    except ValidationError as exc:
        return Response({"code": "invalid_query", "errors": exc.message_dict}, status=400)
    locale = request.query_params.get("locale", "en")
    return Response({"results": [present_revision(r, locale) for r in page], "total_records": len(records),
                     "next_cursor": cursor, "meta": query_metadata(query)})


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def assertion_detail(request, assertion_id):
    revision = public_revisions().filter(assertion_id=assertion_id).first()
    if revision is None:
        return Response({"code": "not_found"}, status=404)
    return Response(present_revision(revision, request.query_params.get("locale", "en")))


@extend_schema(parameters=[OpenApiParameter("focus", str, required=True)], responses={200: dict, 400: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def graph(request):
    try:
        query = ExplorerQuery.parse(request.query_params)
        data = graph_data(query_records(query), query, request.query_params.get("locale", "en"))
    except ValidationError as exc:
        return Response({"code": "invalid_query", "errors": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}, status=400)
    return Response({**data, "meta": query_metadata(query)})
