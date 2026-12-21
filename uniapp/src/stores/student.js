import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http'
import { getStorage, setStorage, removeStorage } from '../utils/platform'
import { gradeLabel } from '../utils/students'

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'
const CURRENT_STUDENT_KEY = 'current_student_id'

// 学生信息是使用导师功能的前置条件：/tutor/start 和 /tutor/chat 都需要 student_id。
// 这里统一负责学生列表的加载、当前学生选择和新建学生。
export const useStudentStore = defineStore('student', () => {
  const students = ref([])
  const currentStudentId = ref(Number(getStorage(CURRENT_STUDENT_KEY)) || null)
  const loaded = ref(false)
  const loading = ref(false)
  const error = ref('')
  // 避免退出登录或切换账号后，旧请求晚返回把上一个账号的学生写回来
  let loadSeq = 0

  const currentStudent = computed(
    () => students.value.find((item) => item.id === currentStudentId.value) || null,
  )
  const hasStudents = computed(() => students.value.length > 0)

  function setCurrentStudent(id) {
    currentStudentId.value = id || null
    if (currentStudentId.value) {
      setStorage(CURRENT_STUDENT_KEY, String(currentStudentId.value))
    } else {
      removeStorage(CURRENT_STUDENT_KEY)
    }
  }

  // 只接受当前账号名下的学生，避免本地残留的旧 id 指向别人的学生
  function selectStudent(id) {
    if (!students.value.some((item) => item.id === id)) return
    setCurrentStudent(id)
  }

  async function load(token) {
    if (!token) return
    const seq = ++loadSeq
    loading.value = true
    error.value = ''

    try {
      const res = await fetchApi(`${baseUrl}/students/`, {
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      })
      if (!res.ok) {
        throw new Error(await readError(res, '加载学生信息失败'))
      }

      const data = await res.json()
      const list = Array.isArray(data?.students) ? data.students : []
      if (seq !== loadSeq) return
      students.value = list

      const selected = list.find((item) => item.id === currentStudentId.value)
      if (selected) {
        setCurrentStudent(selected.id)
      } else if (list.length) {
        setCurrentStudent(list[0].id)
      } else {
        setCurrentStudent(null)
      }
      loaded.value = true
    } catch (err) {
      if (seq !== loadSeq) return
      // 首次加载失败时保持 loaded=false，由界面上提供重试入口；
      // 已经加载过则保留旧数据，避免网络抖动让用户突然无法使用
      error.value = toErrorMessage(err, '加载学生信息失败')
    } finally {
      if (seq === loadSeq) loading.value = false
    }
  }

  async function create(token, { name, grade, region }) {
    const res = await fetchApi(`${baseUrl}/students/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
      },
      body: JSON.stringify({
        name: name?.trim() || null,
        grade,
        region: region?.trim(),
      }),
    })
    if (!res.ok) {
      throw new Error(await readError(res, '保存学生信息失败'))
    }

    const id = await res.json()
    // 先写入本地列表，避免创建成功但随后的列表刷新失败时学生「消失」
    students.value = [
      ...students.value.filter((item) => item.id !== id),
      {
        id,
        name: name?.trim() || `${gradeLabel(grade)}学生`,
        grade,
        region: region?.trim(),
      },
    ]
    setCurrentStudent(id)
    loaded.value = true
    await load(token)
    return id
  }

  function reset() {
    loadSeq += 1
    students.value = []
    loaded.value = false
    loading.value = false
    error.value = ''
    setCurrentStudent(null)
  }

  return {
    students,
    currentStudentId,
    currentStudent,
    hasStudents,
    loaded,
    loading,
    error,
    load,
    create,
    selectStudent,
    reset,
  }
})
