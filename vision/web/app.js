const byId = id => document.getElementById(id)
const video = byId('video')
const frozen = byId('frozen')
const overlay = byId('overlay')
const context = overlay.getContext('2d')
const sampleCanvas = document.createElement('canvas')
const sampleContext = sampleCanvas.getContext('2d')
const probe = document.createElement('canvas')
probe.width = 32
probe.height = 18
const probeContext = probe.getContext('2d', { willReadFrequently: true })
const viewport = byId('viewport')
const gestureRows = [...document.querySelectorAll('[data-gesture]')]
const labels = Object.fromEntries(gestureRows.map(row => [row.dataset.gesture, row.firstElementChild.textContent]))
const hands = [
  [0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12], [9,13,14,15,16],
  [13,17,18,19,20], [0,17],
]
const pages = {
  gesture: ['手势控制', '用笔记本摄像头识别手势，经串口控制曼波机器狗。', '手部关键点'],
  track: ['人员追踪', '查看人体分割与中心坐标，点击画面锁定指定人物。', '人体分割'],
  train: ['分割训练', '从摄像头采集或导入图片，标注人物轮廓并训练模型。', '多边形标注'],
}
let mode = 'gesture'
let stream = null
let opening = false
let revision = 0
let inference = null
let trackSession = crypto.randomUUID()
let trackReady = false
let lastTime = 0
let lastVideoTime = -1
let presentedFrame = 0
let lastFrameAt = 0
let checkedFrame = -1
let darkFrames = 0
let cameraState = 'off'
let statsStart = 0
let previewCount = 0
let resultCount = 0
let rates = ''
let trackResult = null
let sample = null
let polygons = []
let points = []
let dog = { state: 'disconnected', events: [] }
let training = { samples: 0, minimum: 5, training: 'idle' }
let dogVersion = 0
let dogSignature = ''
let availablePorts = []
let availableBle = []
let scanningBle = false
let bleScanned = false

async function request(path, body, keepalive = false, signal = AbortSignal.timeout(5000)) {
  const options = { signal }
  if (body !== undefined) {
    const binary = body instanceof Blob
    options.method = 'POST'
    options.headers = { 'Content-Type': binary ? 'image/jpeg' : 'application/json', 'X-Mambo-Client': 'workbench' }
    options.body = binary ? body : JSON.stringify(body)
    options.keepalive = keepalive
  }
  const response = await fetch(path, options)
  const data = await response.json()
  if (!response.ok) throw new Error(data.error || `请求失败 (${response.status})`)
  return data
}

function invalidateInference(resetTarget = false) {
  revision++
  inference?.abort()
  inference = null
  statsStart = previewCount = resultCount = 0
  rates = ''
  retryAt = 0
  lastTime = 0
  if (resetTarget) {
    trackSession = crypto.randomUUID()
    trackReady = false
    trackResult = null
  }
}

function notice(message = '') {
  byId('notice').hidden = !message
  byId('notice').textContent = message
}

function on(id, handler, event = 'click') {
  byId(id).addEventListener(event, async arg => {
    notice()
    try { await handler(arg) }
    catch (error) { notice(error.message) }
  })
}

function active() {
  return dog.state === 'armed' || dog.state === 'turning'
}

function controls() {
  const connected = Boolean(dog.port)
  const openingPort = dog.state === 'connecting'
  const bluetooth = byId('transport').value === '9600'
  const ble = byId('transport').value === 'ble'
  byId('connect').disabled = !connected && !openingPort && (!byId('ports').value || (ble && scanningBle))
  byId('connect').textContent = openingPort ? '取消连接' : connected ? '断开连接'
    : dog.state === 'error' ? '重新连接' : '连接机器狗'
  for (const id of ['transport', 'ports', 'refresh']) byId(id).disabled = connected || openingPort
  byId('refresh').disabled ||= ble && scanningBle
  byId('refresh').textContent = ble ? scanningBle ? '扫描中' : '扫描' : '↻'
  byId('refresh').setAttribute('aria-label', ble ? '扫描 BLE 设备' : '刷新串口')
  byId('refresh').title = ble ? '扫描 BLE 设备' : '刷新串口'
  byId('show-ble-label').hidden = !ble
  byId('show-ble').disabled = connected || openingPort
  byId('bluetooth-settings').hidden = !bluetooth
  byId('test-link').hidden = !connected
  byId('test-link').disabled = dog.state !== 'ready' || dog.link === 'checking'
  byId('test-link').textContent = dog.link === 'checking' ? '检测中…' : '检测链路'
  byId('arm').disabled = !active() && (cameraState !== 'live' || dog.state !== 'ready' || dog.link === 'checking')
  byId('arm').textContent = active() ? '关闭手势联动' : '启用手势联动'
  byId('direction').disabled = active()
  byId('capture').disabled = cameraState !== 'live'
  byId('discard').disabled = !sample
  byId('undo').disabled = !points.length && !polygons.length
  byId('polygon').disabled = points.length < 3
  byId('save').disabled = !sample || (!polygons.length && points.length < 3) || (points.length > 0 && points.length < 3)
  byId('train').disabled = training.samples < training.minimum || training.training === 'running'
  byId('clear-target').disabled = !trackResult || trackResult.target === 'idle'
}

function portHint() {
  const message = byId('port-hint')
  const bluetooth = byId('transport').value === '9600'
  const ble = byId('transport').value === 'ble'
  const connectionLabel = dog.transport === 'ble' ? dog.name || 'HC-04 BLE' : dog.port
  if (dog.state === 'connecting') {
    message.textContent = dog.transport === 'ble' ? '正在连接 BLE 模块并读取透传特征…'
      : `正在打开 ${dog.target}，Windows 建立连接可能需要几秒。`
  } else if (dog.state === 'error') {
    message.textContent = dog.error
  } else if (dog.port) {
    message.textContent = {
      checking: `${connectionLabel} 已连接，正在等待 STM32 应答。`,
      verified: `${connectionLabel} · STM32 双向通信已验证。`,
      unverified: `${connectionLabel} 已连接，未收到 STM32 应答。旧固件可继续控制，烧录新版后可检测双向链路。`,
    }[dog.link] || `${connectionLabel} 已连接。`
  } else if (ble) {
    message.textContent = scanningBle ? '正在搜索附近的 HC-04 BLE 广播…'
      : bleScanned && !availableBle.some(port => port.suggested || port.uart)
        ? '没有找到 HC-04。确认模块已上电，断开手机上连接的模块，靠近电脑再扫描。'
        : '请选择 HC-04BLE、HC-04LE 或模块的实际名称，可以在网页直接连接。'
  } else if (!bluetooth) {
    message.textContent = 'USB 转 TTL 接 H1，选择适配器对应的 COM 口（115200）。'
  } else if (!availablePorts.some(port => port.kind === 'bluetooth' && port.direction === 'outgoing')) {
    message.textContent = '没有找到蓝牙传出口。给机器狗上电，在 Windows 配对模块后刷新。'
  } else if (!availablePorts.some(port => port.suggested)) {
    message.textContent = '未识别出机器狗模块名称。请在 Windows 配对后刷新，按模块名选择传出 COM 口。'
  } else {
    message.textContent = '选择机器狗模块对应的传出 COM 口。蓝牙模块接 H2，波特率为 9600。'
  }
}

function renderDog(result) {
  const signature = JSON.stringify(result)
  if (signature === dogSignature) return
  dogSignature = signature
  dog = result
  const connected = Boolean(dog.port)
  if (connected || dog.state === 'connecting') {
    const activeTransport = {ble: 'ble', spp: '9600', usb: '115200'}[dog.transport]
    if (activeTransport && byId('transport').value !== activeTransport) {
      byId('transport').value = activeTransport
      renderPorts()
    }
  }
  const portStatus = byId('port-status')
  const dot = document.createElement('span')
  dot.className = `dot ${dog.link === 'verified' ? 'good' : dog.state === 'error' ? 'error' : ''}`
  const statusText = dog.state === 'connecting' ? '正在连接' : dog.state === 'error' ? '连接异常'
    : { checking: '正在检测', verified: '机器狗已连接', unverified: dog.transport === 'ble' ? 'BLE 已连接' : '串口已打开' }[dog.link] || '未连接'
  portStatus.replaceChildren(dot, ` ${statusText}`)
  byId('bottom-status').textContent = connected ? `${dog.name || dog.port} · ${statusText}` : statusText
  if (dog.link === 'verified') {
    const item = [...availableBle, ...availablePorts].find(port => port.device === dog.port)
    if (item) localStorage.setItem('mambo.verified-port', JSON.stringify([item.device, item.label, item.kind]))
  }
  byId('motion-status').textContent = dog.state === 'turning'
    ? (dog.direction === 'right' ? '向右转向' : '向左转向')
    : { armed: '等待手势', error: '通信异常' }[dog.state] || '待机'
  byId('motion-status').className = `status ${active() ? 'good' : dog.state === 'error' ? 'error' : ''}`
  byId('wire').textContent = dog.command || '—'
  const rows = dog.events.map(event => {
    const row = document.createElement('tr')
    for (const key of ['time', 'event', 'wire', 'detail']) {
      row.insertCell().textContent = event[key] || '—'
    }
    return row
  })
  if (rows.length) byId('log-body').replaceChildren(...rows)
  controls()
  portHint()
}

async function dogCommand(action, args = {}, keepalive = false) {
  const version = ++dogVersion
  const result = await request('/api/control', { action, ...args }, keepalive)
  if (version === dogVersion) renderDog(result)
}

function renderPorts() {
  const select = byId('ports')
  const value = select.value
  const bluetooth = byId('transport').value === '9600'
  const ble = byId('transport').value === 'ble'
  const ports = ble ? availableBle.filter(port => port.suggested || port.uart || byId('show-ble').checked)
    : availablePorts.filter(port => bluetooth
    ? port.kind === 'bluetooth' && port.direction !== 'incoming' : port.kind !== 'bluetooth')
  const options = ports.map(port => new Option(
    ble ? `${port.label} · …${port.device.slice(-5)}`
      : `${port.label} · ${port.device}${bluetooth && port.direction !== 'outgoing' ? '（方向未知）' : ''}`, port.device
  ))
  byId('port-label').textContent = ble ? '附近的 HC-04 BLE 模块' : bluetooth ? '蓝牙设备 / 传出 COM 口' : 'USB 转 TTL 串口'
  select.replaceChildren(new Option(ports.length ? '请选择设备'
    : ble ? scanningBle ? '正在扫描…' : '未检测到 BLE 模块' : '未检测到可用串口', ''), ...options)
  if (dog.port && ble && !ports.some(port => port.device === dog.port)) {
    select.add(new Option(dog.name || '已连接的 BLE 模块', dog.port))
  }
  const saved = localStorage.getItem('mambo.verified-port')
  const previous = ports.find(port => JSON.stringify([port.device, port.label, port.kind]) === saved)
  const suggested = ports.filter(port => port.suggested)
  if (dog.port && [...select.options].some(option => option.value === dog.port)) select.value = dog.port
  else if (ports.some(port => port.device === value)) select.value = value
  else if (previous) select.value = previous.device
  else if ((bluetooth || ble) && suggested.length === 1) select.value = suggested[0].device
  else if (!bluetooth && !ble && ports.length === 1) select.value = ports[0].device
  controls()
  portHint()
}

async function getPorts() {
  if (byId('transport').value === 'ble') {
    if (scanningBle || dog.port || dog.state === 'connecting') return
    scanningBle = true
    renderPorts()
    try {
      availableBle = await request('/api/ble-scan', {}, false, AbortSignal.timeout(11000))
      bleScanned = true
    } finally {
      scanningBle = false
      renderPorts()
    }
    return
  }
  availablePorts = await request('/api/ports')
  renderPorts()
}

async function getTraining() {
  training = await request('/api/training')
  byId('sample-count').textContent = `${training.samples} 张已标注`
  byId('training-state').textContent = {
    idle: '未训练', running: '训练中', done: '训练完成', failed: '训练失败',
  }[training.training]
  byId('training-hint').textContent = training.custom
    ? '已生成模型，可在人员追踪中切换。权重和验证结果保存在 vision-data/runs。'
    : `至少标注 ${training.minimum} 张图片。建议分开采集不同光线、姿态与遮挡条件。`
  byId('training-log').hidden = !training.log.length
  byId('training-log').textContent = training.log.join('\n')
  const custom = byId('model').options[1]
  custom.disabled = !training.custom
  custom.text = training.custom ? '自定义模型 · 最近一次成功训练' : '自定义模型（待训练）'
  controls()
}

function sizeCanvas(width, height) {
  if (overlay.width !== width || overlay.height !== height) {
    overlay.width = width
    overlay.height = height
    viewport.style.aspectRatio = `${width} / ${height}`
  }
  viewport.style.aspectRatio = `${width} / ${height}`
}

function clearOverlay() {
  context.clearRect(0, 0, overlay.width, overlay.height)
}

function renderFeed() {
  const showingSample = mode === 'train' && Boolean(sample)
  const live = cameraState === 'live'
  video.hidden = !stream
  frozen.hidden = !showingSample
  overlay.hidden = !live && !showingSample
  const placeholder = byId('placeholder')
  placeholder.hidden = live || showingSample
  placeholder.classList.toggle('over-camera', Boolean(stream))
  byId('camera-heading').textContent = {
    off: '等待摄像头', starting: '正在开启摄像头', waiting: '等待摄像头画面', black: '摄像头画面是黑色的',
  }[cameraState] || ''
  byId('camera-detail').textContent = {
    off: '开启摄像头后，实时画面将在这里显示。',
    starting: '浏览器可能会询问摄像头权限。',
    waiting: '如果长时间没有画面，可关闭后重开，或换一个摄像头。',
    black: '检查镜头遮挡和隐私开关，也可以在上方更换摄像头。',
  }[cameraState] || ''
  byId('camera-dot').className = `dot ${live ? 'good' : cameraState === 'black' ? 'error' : ''}`
  byId('live-mark').hidden = !live || showingSample
  byId('camera').disabled = opening
  byId('camera-device').disabled = opening
  byId('camera').textContent = stream ? '关闭摄像头' : opening ? '正在开启…' : '开启摄像头'
  byId('camera').classList.toggle('primary', !stream)
  byId('feed-title').textContent = showingSample ? '样本标注' : '摄像头预览'
  viewport.classList.toggle('is-clickable', (mode === 'track' && live) || showingSample)
  if (showingSample) sizeCanvas(frozen.width, frozen.height)
  else if (stream && video.videoWidth) sizeCanvas(video.videoWidth, video.videoHeight)
  refreshFrameMeta()
  controls()
}

function refreshFrameMeta() {
  const resolution = mode === 'train' && sample ? `${frozen.width} × ${frozen.height} · 定格`
    : cameraState === 'live' ? `${video.videoWidth} × ${video.videoHeight}${rates}`
    : { off: '摄像头未开启', starting: '正在获取摄像头', waiting: '暂无新画面', black: '已暂停识别' }[cameraState]
  byId('frame-meta').textContent = resolution
}

async function getCameras() {
  if (!navigator.mediaDevices?.enumerateDevices) return
  const cameras = (await navigator.mediaDevices.enumerateDevices()).filter(device => device.kind === 'videoinput')
  const select = byId('camera-device')
  const selected = select.value
  select.replaceChildren(new Option('默认摄像头', ''))
  cameras.filter(device => device.deviceId).forEach((camera, index) => {
    select.add(new Option(camera.label || `摄像头 ${index + 1}`, camera.deviceId))
  })
  select.value = [...select.options].some(option => option.value === selected) ? selected : ''
}

function showCameraState(state) {
  if (state === cameraState) return
  cameraState = state
  if (state !== 'live') {
    invalidateInference(true)
    if (mode === 'gesture') renderGesture({ hands: [], score: 0 })
    if (mode === 'track') renderTrack(null)
    if (active()) dogCommand('stop').catch(() => {})
  }
  renderFeed()
}

function inspectCamera() {
  if (!stream || document.hidden) return
  const now = performance.now()
  if (!lastFrameAt || now - lastFrameAt > 1800) {
    showCameraState('waiting')
    return
  }
  if (presentedFrame === checkedFrame || video.readyState < 2 || !video.videoWidth) return
  checkedFrame = presentedFrame
  probeContext.drawImage(video, 0, 0, probe.width, probe.height)
  const pixels = probeContext.getImageData(0, 0, probe.width, probe.height).data
  let bright = 0
  for (let offset = 0; offset < pixels.length; offset += 4) {
    if (Math.max(pixels[offset], pixels[offset + 1], pixels[offset + 2]) > 12) bright++
  }
  if (bright < 5) {
    if (++darkFrames >= 3) showCameraState('black')
  } else {
    darkFrames = 0
    showCameraState('live')
  }
}

async function stopCamera() {
  invalidateInference(true)
  const previous = stream
  stream = null
  previous?.getTracks().forEach(track => track.stop())
  video.srcObject = null
  lastVideoTime = -1
  presentedFrame = 0
  checkedFrame = -1
  lastFrameAt = 0
  darkFrames = 0
  cameraState = 'off'
  if (mode === 'gesture') renderGesture({ hands: [], score: 0 })
  if (mode === 'track') renderTrack(null)
  renderFeed()
  if (active()) await dogCommand('stop')
}

async function toggleCamera() {
  if (stream) return stopCamera()
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('请在本机浏览器中打开工作台并允许摄像头访问')
  opening = true
  cameraState = 'starting'
  renderFeed()
  try {
    const deviceId = byId('camera-device').value
    stream = await navigator.mediaDevices.getUserMedia({
      audio: false, video: { width: { ideal: 960 }, height: { ideal: 540 }, frameRate: { ideal: 30 }, ...(deviceId && { deviceId: { exact: deviceId } }) },
    })
    video.srcObject = stream
    const source = stream
    showCameraState('waiting')
    stream.getVideoTracks()[0].addEventListener('ended', () => {
      if (source !== stream) return
      stopCamera().catch(error => notice(error.message))
      notice('摄像头连接已中断')
    })
    if (video.requestVideoFrameCallback) {
      const onFrame = (_, metadata) => {
        if (stream !== source) return
        presentedFrame = metadata.presentedFrames
        lastFrameAt = performance.now()
        video.requestVideoFrameCallback(onFrame)
        scheduleFrame()
      }
      video.requestVideoFrameCallback(onFrame)
    }
    video.play().catch(error => {
      if (source === stream) notice(`无法播放摄像头画面：${error.message}`)
    })
    getCameras().catch(() => {})
  } catch (error) {
    await stopCamera()
    throw new Error({
      NotAllowedError: '摄像头权限未开启，请在浏览器地址栏允许访问后重试。',
      NotReadableError: '摄像头无法读取。请先关闭占用摄像头的页面或相机应用，再重试。',
      NotFoundError: '没有找到摄像头，请检查设备是否已启用。',
      OverconstrainedError: '所选摄像头已不可用，请切换到默认摄像头。',
    }[error.name] || `无法开启摄像头：${error.message}`)
  } finally {
    opening = false
    renderFeed()
  }
}

function stroke(pointsToDraw, color, close = false, fill = null) {
  if (!pointsToDraw.length) return
  context.beginPath()
  for (const [x, y] of pointsToDraw) context.lineTo(x * overlay.width, y * overlay.height)
  if (close) context.closePath()
  if (fill) { context.fillStyle = fill; context.fill() }
  context.lineWidth = Math.max(2, overlay.width / 400)
  context.strokeStyle = color
  context.stroke()
}

function drawDots(landmarks, color) {
  context.fillStyle = color
  for (const [x, y] of landmarks) {
    context.beginPath()
    context.arc(x * overlay.width, y * overlay.height, Math.max(2, overlay.width / 330), 0, Math.PI * 2)
    context.fill()
  }
}

function renderGesture(result) {
  byId('recognized').textContent = labels[result.gesture] || (result.hands.length ? '未匹配指定手势' : '—')
  byId('score').textContent = result.score ? `${Math.round(result.score * 100)}%` : '—'
  for (const item of gestureRows) {
    item.classList.toggle('active', item.dataset.gesture === result.gesture)
  }
  if (mode !== 'gesture') return
  clearOverlay()
  for (const hand of result.hands) {
    for (const chain of hands) stroke(chain.map(index => hand[index]), '#45cffc')
    drawDots(hand, '#e4f9ff')
  }
}

function renderTrack(result) {
  trackResult = result
  clearOverlay()
  const people = result?.people ?? []
  for (const person of people) {
    const color = person.tracked ? '#59ebbc' : '#59bdff'
    stroke(person.mask, color, true, person.tracked ? '#43efb454' : '#3ba7f438')
    const [x1, y1, x2, y2] = person.box
    stroke([[x1,y1],[x2,y1],[x2,y2],[x1,y2]], color, true)
    drawDots([person.center], color)
  }
  const lost = result?.target === 'lost'
  const selected = people.find(person => person.tracked) || (!lost && people.length === 1 ? people[0] : null)
  byId('people').textContent = result ? String(people.length) : '—'
  byId('position').textContent = selected ? selected.center.map(value => `${(value * 100).toFixed(1)}%`).join(' / ') : '—'
  byId('target-state').textContent = lost ? '目标丢失' : result?.target === 'tracking'
    ? '追踪中' : result ? (people.length ? '等待点选' : '未检测到人') : '等待画面'
  controls()
}

function drawSource(source, width, height, limit = 640) {
  const scale = Math.min(1, limit / Math.max(width, height))
  const targetWidth = Math.max(1, Math.round(width * scale))
  const targetHeight = Math.max(1, Math.round(height * scale))
  if (sampleCanvas.width !== targetWidth) sampleCanvas.width = targetWidth
  if (sampleCanvas.height !== targetHeight) sampleCanvas.height = targetHeight
  sampleContext.drawImage(source, 0, 0, sampleCanvas.width, sampleCanvas.height)
}

function scheduleFrame() {
  if (document.hidden || cameraState !== 'live') return
  const now = performance.now()
  if (!statsStart) statsStart = now
  previewCount++
  const seconds = (now - statsStart) / 1000
  if (seconds >= 1) {
    rates = ` · 预览 ${Math.round(previewCount / seconds)}`
    if (mode !== 'train') rates += ` · 识别 ${(resultCount / seconds).toFixed(1)}`
    rates += ' 帧/s'
    statsStart = now
    previewCount = resultCount = 0
    refreshFrameMeta()
  }
  infer()
}

async function infer() {
  if (cameraState !== 'live' || document.hidden || mode === 'train' || inference || video.readyState < 2 || video.paused) return
  const now = performance.now()
  if (now < retryAt || now - lastFrameAt > 250 || (mode === 'track' && now - lastTime < 100)) return
  // 摄像头冻结时不重复提交上一帧，串口看门狗会停止转向。
  const frame = presentedFrame
  if (!frame || frame <= lastVideoTime) return
  lastVideoTime = frame
  const job = new AbortController()
  inference = job
  const current = revision
  const currentMode = mode
  const query = new URLSearchParams({
    mode, model: byId('model').value, enhance: byId('enhance').checked ? '1' : '0', session: trackSession,
  })
  try {
    drawSource(video, video.videoWidth, video.videoHeight, currentMode === 'gesture' ? 480 : 640)
    const jpeg = await new Promise(resolve => sampleCanvas.toBlob(resolve, 'image/jpeg', .78))
    if (revision !== current || !jpeg) return
    const timeout = currentMode === 'track' && !trackReady ? 40000 : 5000
    const result = await request(`/api/frame?${query}`, jpeg, false, AbortSignal.any([job.signal, AbortSignal.timeout(timeout)]))
    if (revision !== current || result.busy) return
    if (currentMode === 'gesture') renderGesture(result)
    else {
      trackReady = true
      renderTrack(result)
    }
    resultCount++
    lastTime = now
  } catch (error) {
    if (revision === current && !job.signal.aborted) {
      notice(error.name === 'TimeoutError' ? '识别响应超时，摄像头预览仍可使用。' : error.message)
      retryAt = performance.now() + 2500
      if (active()) dogCommand('stop').catch(() => {})
    }
  } finally {
    if (inference === job) {
      inference = null
      // 推理期间只保留最新画面，完成后无需再等一次摄像头回调。
      if (presentedFrame !== frame) infer()
    }
  }
}

function drawAnnotations() {
  clearOverlay()
  for (const polygon of polygons) stroke(polygon, '#61efbb', true, '#4ef3a84f')
  stroke(points, '#56baff')
  drawDots(points, '#e3f6ff')
  byId('annotation-hint').textContent = sample
    ? `当前轮廓 ${points.length} 个点 · 已完成 ${polygons.length} 个轮廓`
    : '定格后沿人物外缘逐点点击。每个人单独完成一个轮廓。'
  controls()
}

function freeze(source, width, height) {
  drawSource(source, width, height)
  frozen.width = sampleCanvas.width
  frozen.height = sampleCanvas.height
  frozen.getContext('2d').drawImage(sampleCanvas, 0, 0)
  sizeCanvas(frozen.width, frozen.height)
  sample = sampleCanvas.toDataURL('image/jpeg', .9).split(',')[1]
  points = []
  polygons = []
  renderFeed()
  drawAnnotations()
}

function clearSample() {
  sample = null
  polygons = []
  points = []
  drawAnnotations()
  renderFeed()
}

function setMode(next) {
  if (mode === next) return
  if (mode === 'gesture' && active()) dogCommand('stop').catch(error => notice(error.message))
  invalidateInference(true)
  retryAt = 0
  mode = next
  clearOverlay()
  if (mode === 'gesture') renderGesture({ hands: [], score: 0 })
  if (mode === 'track') renderTrack(null)
  const [title, description, meta] = pages[mode]
  byId('page-title').textContent = title
  byId('page-description').textContent = description
  byId('feed-meta').textContent = meta
  for (const button of document.querySelectorAll('[data-mode]')) {
    button.setAttribute('aria-pressed', button.dataset.mode === mode)
  }
  for (const id of ['gesture-card', 'serial-log']) byId(id).hidden = mode !== 'gesture'
  byId('track-card').hidden = mode !== 'track'
  for (const id of ['annotate-card', 'train-card']) byId(id).hidden = mode !== 'train'
  renderFeed()
  if (mode === 'train') drawAnnotations()
  if (mode !== 'gesture') getTraining().catch(error => notice(error.message))
}

document.querySelectorAll('[data-mode]').forEach(button => {
  button.addEventListener('click', () => { notice(); setMode(button.dataset.mode) })
})
on('camera', toggleCamera)
on('camera-device', async () => {
  if (stream) {
    await stopCamera().catch(() => {})
    await toggleCamera()
  }
}, 'change')
on('refresh', getPorts)
on('ports', controls, 'change')
on('transport', async () => { renderPorts(); await getPorts() }, 'change')
on('show-ble', renderPorts, 'change')
on('bluetooth-settings', () => request('/api/bluetooth-settings', {}))
on('test-link', () => dogCommand('probe'))
on('connect', () => {
  if (dog.port || dog.state === 'connecting') return dogCommand('disconnect')
  const port = byId('ports').value
  const transport = byId('transport').value
  return transport === 'ble' ? dogCommand('connect_ble', { port }) : dogCommand('connect', { port, baud: Number(transport) })
})
on('arm', () => dogCommand(active() ? 'stop' : 'arm', { direction: byId('direction').value }))
on('stop', () => dogCommand('stop'))
function resetTracking() {
  invalidateInference(true)
  retryAt = 0
  renderTrack(null)
}
on('model', resetTracking, 'change')
on('enhance', () => { invalidateInference(); retryAt = 0 }, 'change')
on('clear-target', resetTracking)
on('overlay', async event => {
  const bounds = overlay.getBoundingClientRect()
  const x = (event.clientX - bounds.left) / bounds.width
  const y = (event.clientY - bounds.top) / bounds.height
  if (mode === 'train' && sample && points.length < 200) {
    points.push([x, y])
    drawAnnotations()
  } else if (mode === 'track' && trackResult?.people.length) {
    await request('/api/select', { x, y, frame: trackResult.frame, session: trackSession })
  }
})
on('capture', () => {
  if (cameraState === 'live' && (!sample || confirm('丢弃当前未保存的标注并取新帧？'))) {
    freeze(video, video.videoWidth, video.videoHeight)
  }
})
on('upload', async event => {
  const file = event.target.files[0]
  event.target.value = ''
  if (!file || (sample && !confirm('丢弃当前未保存的标注并导入新图？'))) return
  const image = await createImageBitmap(file)
  try { freeze(image, image.width, image.height) }
  finally { image.close() }
}, 'change')
on('undo', () => {
  if (!points.length && polygons.length) points = polygons.pop()
  points.pop()
  drawAnnotations()
})
on('polygon', () => {
  polygons.push(points)
  points = []
  drawAnnotations()
})
on('discard', clearSample)
on('save', async () => {
  const annotation = points.length ? [...polygons, points] : polygons
  await request('/api/sample', { image: sample, polygons: annotation })
  clearSample()
  await getTraining()
})
on('train', async () => {
  await request('/api/train', { epochs: Number(byId('epochs').value), device: byId('device').value })
  await getTraining()
})

document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && active()) dogCommand('stop').catch(error => notice(error.message))
})
function stopWhenHidden() {
  // 即使浏览器暂停请求，服务端和固件也各有超时保护。
  invalidateInference()
  if (active()) dogCommand('stop', {}, true).catch(() => {})
}
document.addEventListener('visibilitychange', () => { if (document.hidden) stopWhenHidden() })
window.addEventListener('pagehide', stopWhenHidden)
window.addEventListener('focus', () => {
  if (!dog.port && dog.state !== 'connecting' && byId('transport').value !== 'ble') getPorts().catch(() => {})
})
let retryAt = 0
setInterval(inspectCamera, 350)
if (!video.requestVideoFrameCallback) setInterval(() => {
  if (stream && video.readyState >= 2 && video.currentTime !== presentedFrame) {
    presentedFrame = video.currentTime
    lastFrameAt = performance.now()
    scheduleFrame()
  }
}, 33)
let polling = false
setInterval(async () => {
  if (polling || document.hidden) return
  polling = true
  const version = dogVersion
  try {
    const result = await request('/api/status')
    if (version === dogVersion) renderDog(result)
    byId('server-health').textContent = '本地服务已连接'
    byId('server-dot').className = 'dot good'
  } catch {
    byId('server-health').textContent = '本地服务已断开'
    byId('server-dot').className = 'dot error'
  } finally {
    polling = false
  }
}, 1100)
setInterval(() => {
  if (!document.hidden && mode === 'train' && training.training === 'running') getTraining().catch(() => {})
}, 1750)
getPorts().catch(error => notice(error.message))
getCameras().catch(() => {})
navigator.mediaDevices?.addEventListener('devicechange', () => getCameras().catch(() => {}))
renderFeed()
