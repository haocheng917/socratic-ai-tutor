<script setup>
import AccountRecordsPage from './AccountRecordsPage.vue'

defineProps({
  token: { type: String, default: '' },
})
defineEmits(['close'])
</script>

<template>
  <AccountRecordsPage kind="orders" :token="token" @close="$emit('close')" />
</template>
