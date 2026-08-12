from django.http import JsonResponse
from projects.models import Project


def getRoutes(request):
    routes = [
        {'GET': '/api/projects'},
        {'GET': '/api/projects/id'},
        {'POST': '/api/projects/id/vote'},
        {'POST': '/api/users/token'},
        {'POST': '/api/users/token/refresh'},
    ]
    return JsonResponse(routes, safe=False)


def getProjects(request):
    projects = Project.objects.all()      # 查出所有项目(Python 对象)

    data = []
    for project in projects:              # 手动转成字典
        data.append({
            'id': str(project.id),        # UUID → 字符串
            'title': project.title,
            'description': project.description,
            'vote_ratio': project.vote_ratio,
            'vote_total': project.vote_total,
            'owner': {
                'id': str(project.owner.id),
                'name': project.owner.name,
            } if project.owner else None,
        })

    return JsonResponse(data, safe=False)