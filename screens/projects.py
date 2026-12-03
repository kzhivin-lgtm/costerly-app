from __future__ import annotations

from use_cases.object_names import object_display_name

from datetime import datetime
from html import escape
from typing import Any, Callable
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import streamlit as st

from styles.projects import apply_projects_css
from ui.layout import render_screen_header, _workflow_title_html
from use_cases.projects import load_projects_workspace
from use_cases.proposal_versions import version_display_number, version_sort_key
from uuid import uuid4


def _money(value: object) -> str:
    try:
        return f"₪{float(value):,.0f}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return "—"


def _calculation_time(value: object, timezone: str | None = None) -> str:
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return escape(str(value))
    if timezone and parsed.tzinfo is not None:
        parsed=parsed.astimezone(ZoneInfo(timezone))
    return parsed.strftime("%d %b %Y, %H:%M")


def _pdf_link(value: object) -> str:
    url = str(value or "").strip()
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return '<span class="projects-pdf-empty">—</span>'
    return (
        f'<a class="projects-pdf-link" href="{escape(url, quote=True)}" '
        'target="_blank" rel="noopener noreferrer" download>PDF</a>'
    )


def _latest_versions(versions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for version in versions:
        project_id = str(version.get("project_id") or "")
        current = latest.get(project_id)
        if current is None or int(version.get("version_number") or 0) > int(current.get("version_number") or 0):
            latest[project_id] = version
    return latest


def _project_row(
    project: dict[str, Any],
    *,
    client_names: dict[str, str],
    version: dict[str, Any] | None,
) -> str:
    summary = version.get("summary") if version else {}
    if not isinstance(summary, dict):
        summary = {}
    return (
        '<div class="projects-project-row">'
        f'<div class="projects-project-name">{escape(str(project.get("name") or "Project"))}</div>'
        f'<div>{escape(client_names.get(str(project.get("client_organization_id") or ""), "—"))}</div>'
        f'<div>{_calculation_time(version.get("approved_at") if version else None, version.get("timezone") if version else None)}</div>'
        f'<div class="projects-total">{_money(summary.get("total"))}</div>'
        f'<div>{_pdf_link(version.get("proposal_pdf_url") if version else None)}</div>'
        '</div>'
    )


def _objects_table(version):
    rows=[]
    for obj in version.get('objects') or []:
        name=escape(object_display_name(obj.get('name') or 'Object'))
        material=escape(str(obj.get('materials') or ''))
        quantity=escape(str(obj.get('quantity') if obj.get('quantity') is not None else '—'))
        rows.append('<tr><td dir="auto">'+name+('<small>'+material+'</small>' if material else '')+'</td>'
                    +'<td>'+quantity+'</td><td>'+_money(obj.get('sale_price_unit'))+'</td>'
                    +'<td>'+_money(obj.get('sale_price_total'))+'</td></tr>')
    if not rows:return ''
    return ('<table class="projects-objects"><thead><tr><th>Object</th><th>Qty</th><th>Unit price</th><th>Total</th></tr></thead>'
            +'<tbody>'+''.join(rows)+'</tbody></table>')


def _open_review_link(version):
    version_id = str(version.get('version_id') or '')
    if not version_id:
        return ''
    key='project_version_'+version_id
    return ('<button type="button" class="projects-open-review" data-streamlit-bridge-key="'
            +escape(key,quote=True)+'">Open File Review</button>')


def _version_rows(versions):
    by_id = {str(v.get('version_id')):v for v in versions}
    children = {}
    roots = []
    for version in versions:
        base = str(version.get('base_version_id') or '')
        if base and base in by_id and base != str(version.get('version_id')):
            children.setdefault(base,[]).append(version)
        else:
            roots.append(version)
    def render(version, nested=False):
        descendants=sorted(children.get(str(version.get('version_id')),[]),key=version_sort_key,reverse=True)
        summary=version.get('summary') or {}
        row=('<span class="projects-version-label"><strong>V'+escape(version_display_number(version))+'</strong>'
             +('<small class="projects-version-source">'+escape(str(version['source_file_name']))+'</small>' if version.get('source_file_name') else '')+'</span>'
             +'<span>'+_calculation_time(version.get('approved_at'),version.get('timezone'))+'</span>'
             +'<span class="projects-total">'+_money(summary.get('total'))+'</span>'
             +_pdf_link(version.get('proposal_pdf_url'))+_summary_link(version.get('proposal_summary_url'))
             +_open_review_link(version))
        attrs=(' data-version-number="'+escape(version_display_number(version),quote=True)+'"'
               +' data-version-id="'+escape(str(version.get('version_id') or ''),quote=True)+'"')
        if descendants:
            return ('<details class="projects-version"'+attrs+'><summary>'+row+'</summary>'
                    +_objects_table(version)+'<div class="projects-subversions">'
                    +''.join(render(v,True) for v in descendants)+'</div></details>')
        return ('<div class="projects-version projects-version-leaf"'+attrs+'><div class="projects-version-row">'
                +row+'</div>'+_objects_table(version)+'</div>')
    return ''.join(render(v) for v in sorted(roots,key=version_sort_key,reverse=True))


def _project_history(project,versions,files):
    project_id=str(project.get('project_id') or '')
    versions=[v for v in versions if str(v.get('project_id') or '')==project_id]
    files=[f for f in files if str(f.get('project_id') or '')==project_id]
    sections=[];file_ids={str(f.get('file_id')) for f in files}
    for source in files:
        file_id=str(source.get('file_id'))
        items=[v for v in versions if str(v.get('source_file_id') or '')==file_id]
        if not items:continue
        sections.append('<details class="projects-file" data-source-file-id="'+escape(file_id,quote=True)+'">'
            +'<summary>'+escape(str(source.get('file_name') or 'File'))+'</summary>'
            +'<div class="projects-version-list">'+_version_rows(items)+'</div></details>')
    legacy=[v for v in versions if str(v.get('source_file_id') or '') not in file_ids]
    # Historical records without a known original remain visible directly;
    # no source-file group is invented for these legacy versions.
    sections.append(_version_rows(legacy))
    return '<div class="projects-history">'+''.join(sections)+'</div>'


def _projects_table(data: dict[str, list[dict[str, Any]]]) -> str:
    partners=data['organizations'];projects=data['projects'];versions=data['versions']
    client_names={str(row.get('organization_id')):str(row.get('name') or '') for row in data['clients']}
    latest=_latest_versions(versions)
    if not projects:
        return '<div class="projects-empty">Projects will appear here after the first proposal is generated</div>'
    def project_markup(project):
        row=_project_row(project,client_names=client_names,version=latest.get(str(project.get('project_id') or '')))
        return ('<details class="projects-project" data-project-id="'+escape(str(project.get('project_id') or ''),quote=True)+'">'
                +'<summary>'+row+'</summary>'+_project_history(project,versions,data.get('files') or [])+'</details>')
    head=('<div class="projects-project-head"><div>Project</div><div>Client</div><div>Calculation</div><div>Total</div><div>PDF</div></div>')
    def partner_markup(partner_id, name, owned):
        return ('<details class="projects-partner" data-partner-id="'+escape(partner_id,quote=True)+'"><summary><span class="projects-partner-name">'
            +escape(name)+'</span><span class="projects-partner-count">'
            +str(len(owned))+' project'+('s' if len(owned)!=1 else '')+'</span></summary>'
            +'<div class="projects-projects-body">'+head+''.join(project_markup(p) for p in owned)+'</div></details>')
    sections=[];assigned=set()
    for partner in partners:
        partner_id=str(partner.get('organization_id') or '')
        owned=[p for p in projects if partner_id and str(p.get('partner_organization_id') or '')==partner_id]
        assigned.update(str(p.get('project_id')) for p in owned)
        if not owned:continue
        sections.append(partner_markup(partner_id, str(partner.get('name') or 'Partner'), owned))
    unassigned=[p for p in projects if str(p.get('project_id')) not in assigned]
    if unassigned:sections.append(partner_markup('unknown', 'Unknown', unassigned))
    return '<div class="projects-table-card">'+''.join(sections)+'</div>'


def render_projects_screen(
    company_id: str,
    *,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    apply_projects_css()
    st.markdown('<div class="projects-screen-active"></div>', unsafe_allow_html=True)
    render_screen_header(
        lambda: st.markdown('<h1 class="projects-title workflow-title">'+_workflow_title_html('All Projects')+'</h1>', unsafe_allow_html=True),
        render_header_controls,
    )
    try:
        data = load_projects_workspace(company_id)
    except Exception:
        st.error("Projects are temporarily unavailable")
        return
    st.markdown('<div class="projects-grouping-label">Grouped by Partner</div>', unsafe_allow_html=True)
    st.markdown(_projects_table(data), unsafe_allow_html=True)
    error=st.session_state.get('project_version_restore_error')
    if error:
        st.markdown('<span data-project-version-restore-failed hidden></span>',unsafe_allow_html=True)
        st.error(error)
    requests=st.session_state.setdefault('project_version_restore_requests',{})
    with st.container(key='projects_open_review_bridges'):
        for version in data['versions']:
            version_id=str(version.get('version_id') or '')
            if not version_id:
                continue
            request=requests.setdefault(version_id,uuid4().hex)
            st.button('Open File Review '+version_id,key='project_version_'+version_id,
                      on_click=_open_project_version,
                      kwargs={'company_id':company_id,'version_id':version_id,'request_id':request})



def _summary_link(url):
    parsed = urlsplit(str(url or ''))
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return ''
    return '<a class="projects-pdf-link" href="'+escape(str(url),quote=True)+'" target="_blank" rel="noopener noreferrer" aria-label="Summary XLS" download>XLS</a>'


def _open_project_version(*, company_id, version_id, request_id):
    from use_cases.project_version_restore import restore_project_version
    from screens.file_review import _default_object_edit, load_file_review_data
    from state.session import reset_new_estimate_session
    try:
        result=restore_project_version(company_id=company_id,version_id=version_id,request_id=request_id)
        run_id=result['run_id'];estimate_id=result['estimate_id']
        data=load_file_review_data(run_id)
        reset_new_estimate_session(clear_upload_widget=False)
        for key in list(st.session_state):
            if str(key).startswith('file_review_object_edits.'):
                st.session_state.pop(key,None)
        st.session_state.current_run_id=run_id
        st.session_state.current_estimate_id=estimate_id
        st.session_state.current_estimate_run_id=run_id
        ignored=set(result.get('ignored_object_ids') or [])
        st.session_state.file_review_object_edits_run_id=run_id
        st.session_state.file_review_saved_ignored_object_ids=ignored
        st.session_state.file_review_object_edits={str(o['object_id']):{**_default_object_edit(o),'ignored':str(o['object_id']) in ignored} for o in data['objects']}
        st.session_state.file_review_initial_object_names={str(o['object_id']):str(o.get('name') or '') for o in data['objects']}
        st.session_state.setdefault('file_review_data_cache',{})[run_id]=data
        st.session_state.file_review_navigation_ready={'company_id':company_id,'run_id':run_id,'data':data}
        st.session_state.setdefault('project_version_restore_requests',{}).pop(version_id,None)
        st.session_state.pop('project_version_restore_error',None)
        st.session_state.screen='file_review'
    except Exception as exc:
        from observability.runtime import report_runtime_failure
        report_runtime_failure('projects.restore_project_version',exc)
        st.session_state.project_version_restore_error='This saved File Review could not be opened. Please try again.'
