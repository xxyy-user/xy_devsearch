from django.http import JsonResponse
from projects.models import Project
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .serializers import ProjectSerializer


@api_view(['GET'])
def getRoutes(request):
    routes = [
        {'GET': '/api/projects'},
        {'GET': '/api/projects/id'},
        {'POST': '/api/projects/id/vote'},
        {'POST': '/api/users/token'},
        {'POST': '/api/users/token/refresh'},
    ]
    return Response(routes)


@api_view(['GET'])
def getProjects(request):
    projects = Project.objects.all()                          # 查出对象
    serializer = ProjectSerializer(projects, many=True)        # 交给序列化器
    return Response(serializer.data)                           # 取出转好的数据


@api_view(['GET'])
def getProject(request, pk):
    project = Project.objects.get(id=pk)
    serializer = ProjectSerializer(project, many=False)     # 单个 → many=False
    return Response(serializer.data)