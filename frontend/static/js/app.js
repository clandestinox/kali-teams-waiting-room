function waitingRoom() {
  return {
    entered: false,
    live: false,
    connected: false,
    musicEnabled: true,
    meetingUrl: '',
    selectedChallenge: '',
    surveyMessage: '',
    activeSlide: 0,
    ws: null,
    reconnectTimer: null,
    slides: [
      {
        title: 'VPS Cloud Premium Dedicados',
        copy: 'Servidores listos para operar servicios críticos con control, rendimiento y soporte cercano.',
        price: 'Desde $14.990/mes',
      },
      {
        title: 'PaaS y Automatización',
        copy: 'Arquitecturas con Ansible, Docker y Kubernetes para acelerar despliegues repetibles.',
        price: 'Infraestructura programable',
      },
      {
        title: 'Ciberseguridad y Hardening',
        copy: 'Monitoreo activo 24/7, reducción de superficie de ataque y control operativo.',
        price: 'Defensa continua',
      },
    ],
    init() {
      setInterval(() => {
        this.activeSlide = (this.activeSlide + 1) % this.slides.length;
      }, 5000);
      this.loadState();
      this.connect();
    },
    async enter() {
      this.entered = true;
      await this.syncAudio();
    },
    async loadState() {
      try {
        const response = await fetch('/api/state', { credentials: 'same-origin' });
        if (!response.ok) return;
        this.applyState(await response.json());
      } catch (_) {
        this.connected = false;
      }
    },
    connect() {
      clearTimeout(this.reconnectTimer);
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      this.ws = new WebSocket(`${protocol}//${window.location.host}/ws`);
      this.ws.onopen = () => {
        this.connected = true;
      };
      this.ws.onmessage = async (event) => {
        const payload = JSON.parse(event.data);
        if (payload.state) this.applyState(payload.state);
        if (payload.event === 'go_live') this.playReadyTone();
        await this.syncAudio();
      };
      this.ws.onclose = () => {
        this.connected = false;
        this.reconnectTimer = setTimeout(() => this.connect(), 1500);
      };
      this.ws.onerror = () => {
        this.connected = false;
        try { this.ws.close(); } catch (_) {}
      };
    },
    applyState(state) {
      this.live = Boolean(state.live);
      this.musicEnabled = Boolean(state.music_enabled);
      this.meetingUrl = state.meeting_url || '';
    },
    async syncAudio() {
      const audio = this.$refs.music;
      if (!audio || !this.entered) return;
      if (!this.musicEnabled) {
        audio.pause();
        return;
      }
      audio.volume = 0.36;
      try {
        await audio.play();
      } catch (_) {}
    },
    playReadyTone() {
      try {
        const context = new AudioContext();
        const osc = context.createOscillator();
        const gain = context.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, context.currentTime);
        osc.frequency.setValueAtTime(1320, context.currentTime + 0.12);
        gain.gain.setValueAtTime(0.001, context.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.18, context.currentTime + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + 0.55);
        osc.connect(gain);
        gain.connect(context.destination);
        osc.start();
        osc.stop(context.currentTime + 0.58);
      } catch (_) {}
    },
    async submitSurvey(option) {
      this.selectedChallenge = option;
      this.surveyMessage = 'Enviando...';
      try {
        const response = await fetch('/api/survey', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ challenge: option }),
        });
        if (!response.ok) throw new Error('request_failed');
        this.surveyMessage = 'Gracias. Registramos tu respuesta.';
      } catch (_) {
        this.surveyMessage = 'No pudimos registrar la respuesta en este intento.';
      }
    },
  };
}
