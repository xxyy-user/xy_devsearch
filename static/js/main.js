// 1. 抓搜索表单和所有分页按钮
let searchForm = document.getElementById('searchForm')
let pageLinks = document.getElementsByClassName('page-link')

// 2. 确认搜索表单存在才继续
if (searchForm) {
  // 3. 给每个分页按钮绑定点击事件
  for (let i = 0; pageLinks.length > i; i++) {
    pageLinks[i].addEventListener('click', function (e) {
      e.preventDefault()
      let page = this.dataset.page

      // 4. 插入隐藏字段携带页码
      searchForm.innerHTML += `<input value=${page} name="page" hidden/>`

      // 5. 提交表单
      searchForm.submit()
    })
  }
}