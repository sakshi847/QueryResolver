# subjects/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import Department, Subject
from .forms import DepartmentForm, SubjectForm

def staff_required(user):
    return user.is_authenticated and (user.is_staff or (hasattr(user, "profile") and getattr(user.profile, "role", None) == "admin"))

@login_required
def departments_list(request):
    qs = Department.objects.all().order_by("name")
    return render(request, "subjects/departments_list.html", {"departments": qs})

@login_required
def subjects_list(request, department_id=None):
    if department_id:
        dept = get_object_or_404(Department, pk=department_id)
        qs = Subject.objects.filter(department=dept)
    else:
        qs = Subject.objects.all()
    return render(request, "subjects/subjects_list.html", {"subjects": qs})


@login_required
@user_passes_test(staff_required)
def department_create(request):
    if request.method == "POST":
        form = DepartmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Department created.")
            return redirect("subjects:departments_list")
    else:
        form = DepartmentForm()
    return render(request, "subjects/department_form.html", {"form": form})

@login_required
@user_passes_test(staff_required)
def department_edit(request, pk):
    dept = get_object_or_404(Department, pk=pk)
    if request.method == "POST":
        form = DepartmentForm(request.POST, instance=dept)
        if form.is_valid():
            form.save()
            messages.success(request, "Department updated.")
            return redirect("subjects:departments_list")
    else:
        form = DepartmentForm(instance=dept)
    return render(request, "subjects/department_form.html", {"form": form, "department": dept})

@login_required
@user_passes_test(staff_required)
def subject_create(request):
    if request.method == "POST":
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Subject created.")
            return redirect("subjects:subjects_list")
    else:
        form = SubjectForm()
    return render(request, "subjects/subject_form.html", {"form": form})

@login_required
@user_passes_test(staff_required)
def subject_edit(request, pk):
    subj = get_object_or_404(Subject, pk=pk)
    if request.method == "POST":
        form = SubjectForm(request.POST, instance=subj)
        if form.is_valid():
            form.save()
            messages.success(request, "Subject updated.")
            return redirect("subjects:subjects_list")
    else:
        form = SubjectForm(instance=subj)
    return render(request, "subjects/subject_form.html", {"form": form, "subject": subj})
