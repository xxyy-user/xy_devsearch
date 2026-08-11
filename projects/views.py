from django.shortcuts import render, redirect
from .models import Project
from .forms import ProjectForm, ReviewForm
from django.contrib.auth.decorators import login_required
from .utils import searchProjects, paginateProjects
from django.contrib import messages


# Create your views here.
def projects(request):
    projects, search_query = searchProjects(request)
    custom_range, projects = paginateProjects(request, projects, 6)

    context = {
        'projects': projects,
        'search_query': search_query,
        'custom_range': custom_range,
    }
    return render(request, 'projects/projects.html', context)

def project(request, pk):
    projectObj = Project.objects.get(id=pk)
    form = ReviewForm()

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)       # 三拍第一步
            review.project = projectObj            # 补表单收不到的字段
            review.owner = request.user.profile
            review.save()                          # 落库

            projectObj.getVoteCount            # 触发计算并更新(property 不加括号)

            messages.success(request, 'Your review was successfully submitted!')
            return redirect('project', pk=projectObj.id)

    context = {'project': projectObj, 'form': form}
    return render(request, 'projects/single-project.html', context)


@login_required(login_url="login")
def createProject(request):
    profile = request.user.profile          # 从 session 拿当前用户的 profile,不信任何前端输入
    form = ProjectForm()

    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES)
        if form.is_valid():
            project = form.save(commit=False)   # 第一拍:装配对象,悬在内存,不落库
            project.owner = profile             # 第二拍:补上表单收不到的字段
            project.save()                      # 第三拍:真正写库

            return redirect('account')

    context = {'form': form}
    return render(request, "projects/project_form.html", context)


@login_required(login_url="login")
def updateProject(request, pk):
    profile = request.user.profile              # 当前登录用户(来自 session,不可伪造)
    project = profile.project_set.get(id=pk)    # ← 关键改动:只在"我的项目"里找,找不到就抛错
    form = ProjectForm(instance=project)        # 上一讲的 instance=:GET 预填

    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES, instance=project)   # instance=:UPDATE 而非 INSERT
        if form.is_valid():
            form.save()
            return redirect('account')

    context = {'form': form}
    return render(request, "projects/project_form.html", context)


@login_required(login_url="login")
def deleteProject(request, pk):
    profile = request.user.profile
    project = profile.project_set.get(id=pk)    # ← 同款改动
    
    if request.method == 'POST':
        project.delete()
        return redirect('account')
    
    context = {'object': project}
    return render(request, 'delete_template.html', context)