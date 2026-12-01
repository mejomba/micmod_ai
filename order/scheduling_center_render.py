"""Shared full-page / fragment renderer for every scheduling centre tab."""
from django.shortcuts import render
from _keenthemes import KTLayout


def render_centre(request,template,context,status=200):
    if request.GET.get('_fragment')=='1':
        response = render(request,'order/scheduling/'+template+'_content.html',context,status=status)
        response['X-Scheduling-Fragment'] = '1'
        return response
    return render(request,'order/scheduling/'+template+'.html',KTLayout.init(context),status=status)
