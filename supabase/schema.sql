-- Asthma AIoT — Supabase schema (chạy 1 lần trong Supabase Dashboard -> SQL Editor)
-- Tạo bảng sự kiện + bucket lưu clip âm thanh 5 giây (.wav)

create table if not exists public.asthma_events (
  id          bigserial primary key,
  created_at  timestamptz not null default now(),
  node_id     text not null,
  seq         bigint not null,
  event_code  integer not null,          -- 1=NORMAL, 2=COUGH, 3=SUSPECTED, 4=WHEEZE
  event_label text not null,
  conf        integer not null,          -- 0..100
  p_normal    real,
  p_cough     real,
  p_wheeze    real,
  hr          integer,                   -- null nếu không đeo MAX30102
  spo2        real,
  source_mode text not null default 'MONITOR', -- CHECK | MONITOR
  audio_url   text,                      -- link file .wav trong Storage (null nếu không gửi clip)
  unique (node_id, seq)
);

create index if not exists idx_asthma_events_created_at
  on public.asthma_events (created_at desc);

create index if not exists idx_asthma_events_node_seq
  on public.asthma_events (node_id, seq desc);

-- Bật RLS + cho phép anon đọc/ghi cho bản prototype nghiên cứu
-- (khi triển khai thật, thu hẹp policy theo auth.uid() hoặc device API key).
alter table public.asthma_events enable row level security;

drop policy if exists "asthma_events_read_all" on public.asthma_events;
create policy "asthma_events_read_all"
  on public.asthma_events for select
  using (true);

drop policy if exists "asthma_events_insert_all" on public.asthma_events;
create policy "asthma_events_insert_all"
  on public.asthma_events for insert
  with check (true);

drop policy if exists "asthma_events_update_all" on public.asthma_events;
create policy "asthma_events_update_all"
  on public.asthma_events for update
  using (true)
  with check (true);

-- Storage bucket lưu clip WAV 5s (16kHz, 16-bit mono ≈ 160 KB/clip)
insert into storage.buckets (id, name, public)
values ('asthma-audio', 'asthma-audio', true)
on conflict (id) do update set public = true;

drop policy if exists "asthma_audio_public_read" on storage.objects;
create policy "asthma_audio_public_read"
  on storage.objects for select
  using (bucket_id = 'asthma-audio');

drop policy if exists "asthma_audio_anon_insert" on storage.objects;
create policy "asthma_audio_anon_insert"
  on storage.objects for insert
  with check (bucket_id = 'asthma-audio');

drop policy if exists "asthma_audio_anon_update" on storage.objects;
create policy "asthma_audio_anon_update"
  on storage.objects for update
  using (bucket_id = 'asthma-audio');
