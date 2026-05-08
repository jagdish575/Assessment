import zipfile
import re
path = 'C:/Users/jagdi/AppData/Local/Packages/5319275A.WhatsAppDesktop_cv1g1gvanyjgm/LocalState/sessions/84401A9EE7F836AB038C1F773AA735A701A70894/transfers/2026-19/File Vault API Complete Task.docx'
with zipfile.ZipFile(path) as z:
    xml = z.read('word/document.xml').decode('utf-8')
text = '\n'.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', xml))
print(text)
