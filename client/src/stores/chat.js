import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useChatStore = defineStore('chat', () => {
    const conversations = ref([])
    const currentConversationId = ref(null)
    const messages = ref([])
    const title = ref('启问')

    function selectConversation(id, conversationTitle) {
        currentConversationId.value = id
        const target = conversationTitle || conversations.value.find((conversation) => conversation.id === id)?.title
        title.value = target || '启问'
    }

    function addConversation(conversation) {
        conversations.value.push(conversation)
    }

    // 清空当前会话，回到「新对话」的欢迎页
    function resetConversation() {
        currentConversationId.value = null
        messages.value = []
        title.value = '启问'
    }

    // 退出登录时把会话相关的状态全部清掉，避免下个账号看到上一个账号的内容
    function reset() {
        conversations.value = []
        resetConversation()
    }

    return {
        conversations,
        currentConversationId,
        messages,
        title,
        selectConversation,
        addConversation,
        resetConversation,
        reset,
    }
})