import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { todayIso } from '../lib/formatDate'
import { useState } from 'react'
import { fetchVehicles } from '../api/vehicles'
import { fetchServices } from '../api/services'
import { fetchDrivers } from '../api/extra'
import { fmtDate } from '../lib/formatDate'
import { createIncident, updateIncident } from '../api/incidents'
import { ISSUE_PHOTO, IssuePhotos, uploadPending } from './IssuePhotos'
import { Field, FormRow, NumberInput, SelectInput, DateInput, TextInput, SectionLabel } from './FormFields'
import { IncidentLog } from './IncidentLog'
import { Documents } from './Documents'

const TYPES = ['Accident', 'Breakdown', 'Damage', 'Other']
const SEVERITIES = ['Minor', 'Moderate', 'Major']
const STATUSES = ['Open', 'In progress', 'Resolved']
const WEATHER = ['Clear / sunny', 'Cloudy', 'Light rain', 'Heavy rain / storm', 'Fog', 'Strong wind', 'Other']

// Sydney's date, not UTC (UTC is still yesterday before ~10-11 am here).
const today = todayIso

function blankForm() {
  return {
    vehicle: '', incident_type: TYPES[0], date: today(), time: '', driver: '', weather: '', at_fault: '', other_party_name: '', other_party_rego: '', other_party_phone: '', severity: SEVERITIES[0], location: '', status: STATUSES[0],
    cost: '', description: '', new_update: '', resolution: '', resolved_date: '', fixed_by_service: '',
  }
}

function fromIncident(x) {
  return {
    vehicle: x.vehicle, incident_type: x.incident_type, date: x.date, time: (x.time || '').slice(0, 5), driver: x.driver ?? '', weather: x.weather || '', at_fault: x.at_fault || '',
    other_party_name: x.other_party_name || '', other_party_rego: x.other_party_rego || '', other_party_phone: x.other_party_phone || '', severity: x.severity,
    location: x.location || '', status: x.status, cost: x.cost ?? '', description: x.description || '',
    new_update: '', resolution: x.resolution || '', resolved_date: x.resolved_date || '', fixed_by_service: x.fixed_by_service ?? '',
  }
}

export function IncidentForm({ incident, onDone, onSaved, onError }) {
  const isEdit = Boolean(incident && incident.id)
  const [form, setForm] = useState(() => (isEdit ? fromIncident(incident) : { ...blankForm(), ...(incident ?? {}) }))
  const queryClient = useQueryClient()
  const vehiclesQuery = useQuery({ queryKey: ['vehicles', ''], queryFn: () => fetchVehicles('') })
  const driversQuery = useQuery({ queryKey: ['drivers'], queryFn: fetchDrivers })
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }))
  // Picking the van fills in its usual driver (if none is picked yet); it can be changed.
  const setVehicle = (id) =>
    setForm((f) => {
      const van = (vehiclesQuery.data ?? []).find((v) => v.id === id)
      return { ...f, vehicle: id, driver: f.driver || van?.driver || '' }
    })
  // The van's service jobs, so a repair done as a service can be linked: its price is the one that counts.
  const jobsQuery = useQuery({
    queryKey: ['services', 'for-incident', form.vehicle],
    queryFn: () => fetchServices({ vehicle: form.vehicle, page_size: 100 }),
    enabled: Boolean(form.vehicle),
  })
  const jobs = (jobsQuery.data?.results ?? []).filter((s) => s.service_type !== 'Van wash' || s.id === form.fixed_by_service)
  const linked = Boolean(form.fixed_by_service)
  // Damage photos picked on a new incident, uploaded once it's saved.
  const [pendingPhotos, setPendingPhotos] = useState([])
  // The other party's boxes show for an accident, when already filled in, or when asked for.
  const [otherAsked, setOtherAsked] = useState(false)
  const otherOpen = otherAsked || form.incident_type === 'Accident' || Boolean(form.other_party_name || form.other_party_rego || form.other_party_phone)

  const mutation = useMutation({
    mutationFn: async () => {
      const payload = { ...form, time: form.time || null, driver: form.driver || null, cost: form.cost || null, resolved_date: form.resolved_date || null, fixed_by_service: form.fixed_by_service || null }
      if (isEdit) return updateIncident(incident.id, payload)
      const saved = await createIncident(payload)
      const photos = await uploadPending(pendingPhotos, { kind: ISSUE_PHOTO, vehicle: saved.vehicle, incident: saved.id })
      return { ...saved, photoProblem: photos }
    },
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ['attachments'] })
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      const p = saved?.photoProblem
      if (p?.failed) onError(`Incident logged, but ${p.failed} photo${p.failed === 1 ? '' : 's'} didn't upload${p.why ? `: ${p.why}` : ''}. Open the incident to add ${p.failed === 1 ? 'it' : 'them'} again.`)
      else onSaved(isEdit ? 'Incident updated.' : 'Incident logged.')
      onDone(true)
    },
    onError: (err) => {
      const data = err?.response?.data
      onError(data?.detail ?? data?.resolution?.[0] ?? data?.fixed_by_service?.[0] ?? data?.time?.[0] ?? data?.driver?.[0] ?? 'Could not save incident.')
    },
  })

  const vehicleOptions = vehiclesQuery.data ?? []
  const resolved = form.status === 'Resolved'
  const setStatus = (status) =>
    setForm((f) => ({ ...f, status, resolved_date: status === 'Resolved' ? f.resolved_date || today() : '' }))

  return (
    <div className="p-6">
      <h2 className="mb-4 text-[15px] font-semibold text-ink">{isEdit ? 'Edit incident' : 'Log an incident'}</h2>
      <SectionLabel>What happened</SectionLabel>
      <FormRow>
        <Field label="Vehicle">
          <select value={form.vehicle} onChange={(e) => setVehicle(e.target.value ? Number(e.target.value) : '')} className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm">
            <option value="">Select vehicle…</option>
            {vehicleOptions.map((v) => <option key={v.id} value={v.id}>{v.label} ({v.rego})</option>)}
          </select>
        </Field>
        <Field label="Type">
          <SelectInput value={form.incident_type} onChange={set('incident_type')} options={TYPES} />
        </Field>
      </FormRow>
      <FormRow>
        <Field label="Date">
          <DateInput value={form.date} onChange={set('date')} />
        </Field>
        <Field label="Time (optional)">
          <input type="time" value={form.time} onChange={(e) => set('time')(e.target.value)} className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm" />
        </Field>
      </FormRow>
      <FormRow>
        <Field label="Location">
          <TextInput value={form.location} onChange={set('location')} placeholder="e.g. Highway 1, near Depot" />
        </Field>
        <Field label="Severity">
          <SelectInput value={form.severity} onChange={set('severity')} options={SEVERITIES} />
        </Field>
      </FormRow>
      <div className="mb-3">
        <Field label="Description">
          <textarea
            value={form.description}
            onChange={(e) => set('description')(e.target.value)}
            rows={5}
            placeholder="What happened, in the driver's words"
            className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm"
          />
        </Field>
        <IssuePhotos
          incident={isEdit ? incident.id : null}
          vehicle={form.vehicle}
          label="Photos of the damage"
          pending={pendingPhotos}
          onPendingChange={setPendingPhotos}
        />
      </div>

      <SectionLabel>Driver</SectionLabel>
      <FormRow>
        <Field label="Driver (who was driving)">
          <select value={form.driver} onChange={(e) => set('driver')(e.target.value ? Number(e.target.value) : '')} className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm">
            <option value="">Not known / no driver</option>
            {(driversQuery.data ?? [])
              .filter((d) => d.active || d.id === form.driver)
              .map((d) => <option key={d.id} value={d.id}>{d.shortName}</option>)}
          </select>
        </Field>
        <Field label="Was our driver at fault?">
          <select value={form.at_fault} onChange={(e) => set('at_fault')(e.target.value)} className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm">
            <option value="">Not answered</option>
            <option>Yes</option>
            <option>No</option>
            <option>Not sure</option>
          </select>
        </Field>
      </FormRow>
      <FormRow>
        <Field label="Weather">
          <select value={form.weather} onChange={(e) => set('weather')(e.target.value)} className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm">
            <option value="">Not entered</option>
            {WEATHER.map((w) => <option key={w}>{w}</option>)}
          </select>
        </Field>
      </FormRow>

      <SectionLabel>Other party</SectionLabel>
      {otherOpen ? (
        <>
          <FormRow>
            <Field label="Name">
              <TextInput value={form.other_party_name} onChange={set('other_party_name')} placeholder="e.g. John Smith" />
            </Field>
            <Field label="Rego">
              <TextInput value={form.other_party_rego} onChange={set('other_party_rego')} placeholder="e.g. ABC12D" />
            </Field>
          </FormRow>
          <FormRow>
            <Field label="Phone">
              <TextInput value={form.other_party_phone} onChange={set('other_party_phone')} placeholder="e.g. 0412 345 678" />
            </Field>
          </FormRow>
        </>
      ) : (
        <button type="button" onClick={() => setOtherAsked(true)} className="mb-3 rounded-md border border-dashed border-line bg-white px-3 py-1.5 text-xs font-semibold text-primary hover:bg-[#f5f8fc]">
          + Another car or person was involved
        </button>
      )}

      <SectionLabel>Status &amp; cost</SectionLabel>
      <FormRow>
        <Field label="Status">
          <SelectInput value={form.status} onChange={setStatus} options={STATUSES} />
        </Field>
        <Field label="Cost ($)">
          {linked ? (
            <div className="rounded-md border border-line bg-[#f5f5f5] px-2.5 py-2 text-sm text-off">Counted on the service job →</div>
          ) : (
            <NumberInput value={form.cost} onChange={set('cost')} placeholder="e.g. 850" />
          )}
        </Field>
      </FormRow>
      <FormRow>
        <Field label="Fixed by a service job? (so the price isn't counted twice)">
          <select
            value={form.fixed_by_service}
            onChange={(e) => set('fixed_by_service')(e.target.value ? Number(e.target.value) : '')}
            disabled={!form.vehicle || (jobsQuery.isSuccess && jobs.length === 0)}
            className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm disabled:cursor-not-allowed disabled:bg-[#f5f5f5] disabled:text-off"
          >
            <option value="">
              {!form.vehicle ? 'Pick the van first' : jobsQuery.isSuccess && jobs.length === 0 ? 'No service jobs for this van yet' : 'No: the cost here is the cost'}
            </option>
            {jobs.map((s) => (
              <option key={s.id} value={s.id}>
                {s.service_type} · {fmtDate(s.date)} · {s.cost ? `$${s.cost}` : 'no price yet'}
              </option>
            ))}
          </select>
        </Field>
      </FormRow>
      {form.vehicle && jobsQuery.isSuccess && jobs.length === 0 && (
        <p className="-mt-2 mb-3 text-xs text-off">
          If the repair was done as a service job, log it with <b>+ Log service</b> first, then come back and pick it here.
        </p>
      )}
      {linked && (
        <p className="-mt-2 mb-3 text-xs text-off">
          The price of that service job is the one that counts in the spending figures. This incident's own cost is left out, so the same repair is never added twice.
        </p>
      )}
      <div className="mb-4 pt-1">
        <div className="mb-2 text-[13px] font-semibold text-ink">Updates</div>
        {isEdit && (
          <div className="mb-3">
            <IncidentLog updates={incident.updates} />
          </div>
        )}
        <Field label={isEdit ? 'Add an update (saved with the date and your name)' : 'First update (optional)'}>
          <textarea
            value={form.new_update}
            onChange={(e) => set('new_update')(e.target.value)}
            rows={2}
            placeholder="e.g. Quote received $420, booked for Thursday"
            className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm"
          />
        </Field>
      </div>
      {resolved && (
        <div className="mb-4 rounded-md border border-[#a7e3bc] bg-ok-bg/40 p-3">
          <FormRow>
            <Field label="Resolution: what was done *">
              <textarea
                value={form.resolution}
                onChange={(e) => set('resolution')(e.target.value)}
                rows={2}
                placeholder="e.g. Rear window replaced by SAM Mobile Glass, $420, paid"
                className="w-full rounded-md border border-line bg-white px-2.5 py-2 text-sm"
              />
            </Field>
            <Field label="Resolved date">
              <DateInput value={form.resolved_date} onChange={set('resolved_date')} />
            </Field>
          </FormRow>
          <p className="mt-2 text-xs text-off">
            {isEdit
              ? "Attach the mechanic's invoice (photo, PDF or HEIC) in the Files box at the bottom."
              : "Save first, then open the incident to attach the mechanic's invoice."}
            {linked && ' The price is on the service job, so the invoice can go there too.'}
          </p>
        </div>
      )}
      <div className="flex items-center gap-3">
        <button
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !form.vehicle || (resolved && !form.resolution.trim())}
          className="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-50"
        >
          {mutation.isPending ? 'Saving…' : isEdit ? 'Save changes' : 'Save incident'}
        </button>
        <button onClick={() => onDone(isEdit)} className="rounded-md border border-line bg-white px-4 py-2 text-sm font-medium hover:bg-[#f5f5f5]">
          Cancel
        </button>
      </div>
      {isEdit && (
        <div className="mt-6 border-t border-line pt-5">
          <h3 className="mb-1 text-[14px] font-semibold text-ink">Files: invoice or quote</h3>
          <p className="mb-3 text-xs text-off">The mechanic's invoice or quote, as a photo, PDF or HEIC. Kept in Google Drive under Documents for this van.</p>
          <Documents incident={incident.id} vehicle={incident.vehicle} compact />
        </div>
      )}
    </div>
  )
}
