from focus.models import News
from rest_framework import viewsets
from rest_framework.response import Response
from django.core.cache import cache
from .serializers import NewsSerializer

# Key/TTL used to cache the serialized news list. The list endpoint is the
# hot path for the 100 QPS load test, so we serve it from an in-memory cache
# and only hit the DB/serializer when the cache is cold or has expired.
NEWS_LIST_CACHE_KEY = 'news_list'
NEWS_LIST_CACHE_TTL = 5  # seconds


class NewsViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows news to be viewed or edited.

    The `list` action is cached for a few seconds so the endpoint can sustain
    a 100 QPS load test without re-querying the database on every request.
    Writes (create/update/delete) invalidate the cache so newly scraped news
    still appears quickly.
    """
    queryset = News.objects.all().order_by('-time')
    serializer_class = NewsSerializer

    def list(self, request, *args, **kwargs):
        data = cache.get(NEWS_LIST_CACHE_KEY)
        if data is None:
            queryset = self.filter_queryset(self.get_queryset())
            serializer = self.get_serializer(queryset, many=True)
            data = serializer.data
            cache.set(NEWS_LIST_CACHE_KEY, data, NEWS_LIST_CACHE_TTL)
        return Response(data)

    def perform_create(self, serializer):
        super().perform_create(serializer)
        cache.delete(NEWS_LIST_CACHE_KEY)

    def perform_update(self, serializer):
        super().perform_update(serializer)
        cache.delete(NEWS_LIST_CACHE_KEY)

    def perform_destroy(self, instance):
        super().perform_destroy(instance)
        cache.delete(NEWS_LIST_CACHE_KEY)
