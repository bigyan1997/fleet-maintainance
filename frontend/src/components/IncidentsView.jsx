import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { fetchDrivers } from '../api/extra'
import { fetchVehicles } from '../api/vehicles'
import { deleteIncident, fetchIncidents } from '../api/incidents'
import { ConfirmDialog } from './ConfirmDialog'
import { DetailModal } from './DetailModal'
import { IssuePhotoStrip } from './IssuePhotos'
import { IncidentLog } from './IncidentLog'
import { fmtDate, fmtDayDate } from '../lib/formatDate'

// "14:30:00" -> "2:30 pm" (blank if no time was entered).
const fmtTime = (t) => {
  if (!t) return ''
  const [h, m] = t.split(':').map(Number)
  return `${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'am' : 'pm'}`
}

const TYPES = ['Accident', 'Breakdown', 'Damage', 'Other']
const STATUSES = ['Open', 'In progress', 'Resolved']
const STATUS_BADGE = { Open: 'bg-due-bg text-due', 'In progress': 'bg-warn-bg text-warn', Resolved: 'bg-ok-bg text-ok' }

export function IncidentsView({ onEdit, onAdd }) {
  const [vehicle, setVehicle] = useState('')
  const [type, setType] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [driver, setDriver] = useState('')
  const [search, setSearch] = useState('')
  const [detail, setDetail] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const queryClient = useQueryClient()

  const vehiclesQuery = useQuery({ queryKey: ['vehicles', ''], queryFn: () => fetchVehicles('') })
  const driversQuery = useQuery({ queryKey: ['drivers'], queryFn: fetchDrivers })
  const filters = { vehicle: vehicle || undefined, incident_type: type || undefined, status: statusFilter || undefined, driver: driver || undefined, search: search || undefined, page_size: 1000 }
  const incidentsQuery = useQuery({ queryKey: ['incidents', filters], queryFn: () => fetchIncidents(filters) })

  const deleteMutation = useMutation({
    mutationFn: deleteIncident,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      setDeleteTarget(null)
      setDetail(null)
    },
  })

  const clearFilters = () => { setVehicle(''); setType(''); setStatusFilter(''); setDriver(''); setSearch('') }
  const rows = incidentsQuery.data?.results ?? []
  const count = incidentsQuery.data?.count ?? 0
  const hasFilters = Boolean(vehicle || type || statusFilter || driver || search)

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex items-center justify-between border-b border-line px-3.5 py-3">
        <h2 className="text-[15px] font-semibold text-ink">Incidents &amp; breakdowns</h2>
        <button onClick={onAdd} className="rounded-md border border-[#fca5a5] bg-white px-3 py-1.5 text-xs font-medium text-due hover:bg-due-bg">Log incident</button>
      </div>
      <div className="flex flex-wrap items-end gap-2.5 border-b border-line bg-[#fafafa] p-3">
        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium tracking-wide text-off uppercase">Vehicle</label>
          <select value={vehicle} onChange={(e) => setVehicle(e.target.value)} className="h-[34px] rounded-md border border-line px-2.5 text-[13px]">
            <option value="">All vehicles</option>
            {(vehiclesQuery.data ?? []).map((v) => <option key={v.id} value={v.id}>{v.label} ({v.rego})</option>)}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium tracking-wide text-off uppercase">Type</label>
          <select value={type} onChange={(e) => setType(e.target.value)} className="h-[34px] rounded-md border border-line px-2.5 text-[13px]">
            <option value="">All types</option>
            {TYPES.map((t) => <option key={t}>{t}</option>)}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium tracking-wide text-off uppercase">Status</label>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="h-[34px] rounded-md border border-line px-2.5 text-[13px]">
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s}>{s}</option>)}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium tracking-wide text-off uppercase">Driver</label>
          <select value={driver} onChange={(e) => setDriver(e.target.value)} className="h-[34px] rounded-md border border-line px-2.5 text-[13px]">
            <option value="">All drivers</option>
            {(driversQuery.data ?? []).map((d) => <option key={d.id} value={d.id}>{d.shortName}{d.active ? '' : ' (left)'}</option>)}
          </select>
        </div>
        <div className="flex min-w-[180px] flex-1 flex-col gap-1">
          <label className="text-[11px] font-medium tracking-wide text-off uppercase">Search</label>
          <input type="text" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Van 1, rego, make, description…" className="h-[34px] rounded-md border border-line px-2.5 text-[13px]" />
        </div>
        <button onClick={clearFilters} className="h-[34px] rounded-md border border-line bg-white px-3 text-xs font-medium hover:bg-[#f5f5f5]">Clear</button>
        <span className="ml-auto self-center text-xs text-off">{count} record{count === 1 ? '' : 's'}</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-[13px]">
          <thead>
            <tr className="border-b border-line bg-[#fafafa] text-xs text-off">
              <th className="px-3 py-2.5 text-left font-medium">Vehicle</th>
              <th className="px-3 py-2.5 text-left font-medium">Type</th>
              <th className="px-3 py-2.5 text-left font-medium">Date</th>
              <th className="px-3 py-2.5 text-left font-medium">Driver</th>
              <th className="px-3 py-2.5 text-left font-medium">Severity</th>
              <th className="px-3 py-2.5 text-left font-medium">Status</th>
              <th className="px-3 py-2.5 text-left font-medium">Cost</th>
              <th className="px-3 py-2.5 text-left font-medium">Description</th>
              <th className="px-3 py-2.5" />
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr><td colSpan={9} className="px-3 py-10 text-center text-off">{hasFilters ? 'No incidents match the current filters.' : 'No incidents logged.'}</td></tr>
            ) : (
              rows.map((x) => (
                <tr key={x.id} className="cursor-pointer border-b border-[#f0f0f0] hover:bg-[#fafafa]" onClick={() => setDetail(x)}>
                  <td className="max-w-[260px] overflow-hidden px-3 py-2.5 text-ellipsis whitespace-nowrap">{x.vehicleLabel}</td>
                  <td className="px-3 py-2.5">{x.incident_type}</td>
                  <td className="px-3 py-2.5 whitespace-nowrap">{fmtDayDate(x.date)}{x.time && <span className="text-xs text-off"> · {fmtTime(x.time)}</span>}</td>
                  <td className="px-3 py-2.5 whitespace-nowrap">{x.driverName || <span className="text-off">—</span>}{x.at_fault === 'Yes' && <span className="ml-1.5 rounded-full bg-due-bg px-1.5 py-0.5 text-[11px] font-medium text-due">at fault</span>}</td>
                  <td className="px-3 py-2.5">{x.severity}</td>
                  <td className="px-3 py-2.5"><span className={'rounded-full px-2 py-0.5 text-[11px] font-medium ' + (STATUS_BADGE[x.status] ?? '')}>{x.status}</span></td>
                  <td className="px-3 py-2.5 whitespace-nowrap">{x.fixed_by_service ? <span className="text-xs text-off" title={`Paid for on the service job: ${x.fixedByLabel}`}>on service job</span> : x.cost ? `$${x.cost}` : '—'}</td>
                  <td className="max-w-[360px] overflow-hidden px-3 py-2.5 text-ellipsis whitespace-nowrap text-off">
                    {x.fileCount > 0 && <span className="mr-1.5 rounded bg-[#eef5fc] px-1.5 py-0.5 text-[11px] font-medium text-primary" title="Invoice or other files attached">📎 {x.fileCount}</span>}
                    {x.description || '—'}
                  </td>
                  <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                    <button onClick={() => onEdit(x)} className="mr-1 rounded px-1.5 py-1 text-off hover:bg-[#f0f0f0]" title="Edit">✎</button>
                    <button onClick={() => setDeleteTarget(x)} className="rounded px-1.5 py-1 text-off hover:bg-due-bg hover:text-due" title="Delete">✕</button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {detail && (
        <DetailModal
          title={detail.vehicleLabel}
          subtitle={detail.vehicleSub}
          vehicleId={detail.vehicle}
          rows={[
            ['Type', detail.incident_type], ['Date', fmtDayDate(detail.date) + (detail.time ? ` · ${fmtTime(detail.time)}` : '')], ['Driver', detail.driverName || 'not entered'], ['Weather', detail.weather || 'not entered'], ['Driver at fault?', detail.at_fault || 'not answered'],
            ...(detail.other_party_name || detail.other_party_rego || detail.other_party_phone
              ? [['Other party', [detail.other_party_name, detail.other_party_rego && `rego ${detail.other_party_rego}`, detail.other_party_phone].filter(Boolean).join(' · ')]]
              : []), ['Severity', detail.severity],
            ['Status', detail.status], ['Location', detail.location || '—'], ['Cost', detail.cost ? `$${detail.cost}` : '—'],
            ['Description', detail.description || '—'],
            ['Updates', <div key="updates" className="text-left font-normal"><IncidentLog updates={detail.updates} /></div>],
            ...(detail.status === 'Resolved'
              ? [['Resolution', detail.resolution || '—'], ['Resolved date', fmtDate(detail.resolved_date) || '—']]
              : []),
          ]}
          extra={<IssuePhotoStrip incident={detail.id} label="Photos of the damage" />}
          onClose={() => setDetail(null)}
          onEdit={() => { onEdit(detail); setDetail(null) }}
        />
      )}
      {deleteTarget && (
        <ConfirmDialog title="Delete incident record?" message="This can't be undone." confirming={deleteMutation.isPending} onCancel={() => setDeleteTarget(null)} onConfirm={() => deleteMutation.mutate(deleteTarget.id)} />
      )}
    </div>
  )
}
