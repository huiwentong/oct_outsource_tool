from typing import Any


def check_before_upload(submission: dict[str, Any]) -> str | None:
    """在这里填写上传前检查。返回问题描述会中止上传，返回空字符串或不返回则通过。

    submission 包含 project、entity、task_name、step、submit_type、comment、
    upload_files、previews、publish_options 和 ftp。文件列表中的元素为路径字符串。
    检查在后台线程执行，请勿直接操作界面或打印含 FTP 密码的完整字典。
    """
    # 在此处添加检查逻辑，例如：
    # if submission["submit_type"] == "publish" and not submission["upload_files"]:
    #     return "请选择需要上传的文件"
    print(submission)
    if len(submission["comment"]) < 5:
        return "提交备注不能少于5个字符"

    if submission['submit_type'] == 'publish':
        for k,v in submission['publish_options'].items():
            if not v:
                return f"publish_options中的{k}值为空！请给定信息再行提交!"

    if submission['step'] ==  'mod':
        pass
    elif submission['step'] == 'tex':
        pass
    


    return "这是测试，当然不能够提交啦！"
