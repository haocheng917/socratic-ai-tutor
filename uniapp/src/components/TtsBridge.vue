<template>
  <view class="tts-bridge" :ttsPayload="payload" :change:ttsPayload="ttsPlayer.onPayloadChange" />
</template>

<script>
// 逻辑层只负责把 base64 传过去；真正的播放发生在下面 renderjs 的 webview 层
export default {
  name: 'TtsBridge',
  props: {
    payload: { type: Object, default: null },
  },
  emits: ['ended'],
  methods: {
    handleEnded() {
      this.$emit('ended')
    },
  },
}
</script>

<script module="ttsPlayer" lang="renderjs">
export default {
  data() {
    return {
      audio: null,
      objectUrl: '',
      owner: null,
    }
  },
  methods: {
    onPayloadChange(value, oldValue, ownerInstance) {
      this.owner = ownerInstance
      if (!value) return
      if (value.action === 'stop') {
        this.stop()
        return
      }
      if (value.action === 'play' && value.base64) {
        this.play(value)
      }
    },

    play(value) {
      this.stop()
      try {
        const binary = atob(value.base64)
        const bytes = new Uint8Array(binary.length)
        for (let i = 0; i < binary.length; i += 1) {
          bytes[i] = binary.charCodeAt(i)
        }

        const blob = new Blob([bytes], { type: value.mime || 'audio/mpeg' })
        const objectUrl = URL.createObjectURL(blob)
        const audio = new Audio(objectUrl)
        this.audio = audio
        this.objectUrl = objectUrl

        const finish = () => {
          this.stop()
          this.owner?.callMethod('handleEnded')
        }
        audio.onended = finish
        audio.onerror = finish
        audio.play().catch((error) => {
          console.warn('App 音频播放失败：', error)
          finish()
        })
      } catch (error) {
        console.warn('App 音频初始化失败：', error)
        this.stop()
        this.owner?.callMethod('handleEnded')
      }
    },

    stop() {
      if (this.audio) {
        try {
          this.audio.pause()
        } catch (error) {
          // 已经停止
        }
        this.audio = null
      }
      if (this.objectUrl) {
        URL.revokeObjectURL(this.objectUrl)
        this.objectUrl = ''
      }
    },
  },
  beforeDestroy() {
    this.stop()
  },
}
</script>
