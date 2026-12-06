function adminRoom() {
  return {
    state: { live: false, music_enabled: true, meeting_url: '', connected: 0 },
    metrics: { connected: 0, recent_leads: [] },
    meetingUrl: '',
    message: '',
    timer: null,
    init() {
      this.refresh();
      this.timer = setInterval(() => this.refresh(), 2500);
    },
    async refresh() {
      try {
        const response = await fetch('/api/admin/metrics', { credentials: 'same-origin' });
        if (!response.ok) throw new Error('metrics_failed');
        this.metrics = await response.json();
        this.state = this.metrics.state || this.state;
        if (!this.meetingUrl) this.meetingUrl = this.state.meeting_url || '';
      } catch (_) {
        this.message = 'No fue posible refrescar métricas.';
      }
    },
    async updateState(payload) {
      this.message = 'Aplicando cambio...';
      const response = await fetch('/api/admin/state', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        this.message = data.detail || 'No fue posible aplicar el cambio.';
        return;
      }
      this.message = 'Cambio aplicado.';
      await this.refresh();
    },
    toggleMusic() {
      this.updateState({ music_enabled: !this.state.music_enabled });
    },
    goLive() {
      this.updateState({ live: true, meeting_url: this.meetingUrl });
    },
    stopLive() {
      this.updateState({ live: false });
    },
  };
}
