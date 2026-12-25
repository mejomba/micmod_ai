"""Shared full-page / fragment renderer for every scheduling centre tab."""
from django.shortcuts import render
from _keenthemes import KTLayout
from .scheduling_center_saved import panel_context


def render_centre(request,template,context,status=200):
    context.update(panel_context(request,context))
    if request.GET.get('_fragment')=='1':
        response = render(request,'order/scheduling/'+template+'_content.html',context,status=status)
        response['X-Scheduling-Fragment'] = '1'
        if hasattr(request,'sc_canonical_query'):
            response['X-Scheduling-Query'] = request.sc_canonical_query
        return response
    return render(request,'order/scheduling/'+template+'.html',KTLayout.init(context),status=status)
