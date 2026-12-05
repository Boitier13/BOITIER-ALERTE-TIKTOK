' ---------------------------------------------------------------------------
'  LiveAlert TikTok - creation des raccourcis Windows
' ---------------------------------------------------------------------------
'  Utilisation :
'     double-clic                     -> raccourci sur le Bureau + au demarrage
'     cscript //nologo ...vbs bureau  -> raccourci sur le Bureau seulement
'     cscript //nologo ...vbs demarrage -> demarrage automatique seulement
' ---------------------------------------------------------------------------

Option Explicit

Dim fso, shell, dossier, pythonw, script, icone, mode
Dim lienBureau, lienDemarrage

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

dossier = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = dossier & "\.venv\Scripts\pythonw.exe"
script = dossier & "\LiveAlert.pyw"
icone = dossier & "\livealert.ico"

If Not fso.FileExists(pythonw) Then
    MsgBox "L'installation n'est pas terminee." & vbCrLf & vbCrLf & _
           "Lance d'abord 1-Installer.bat", vbExclamation, "LiveAlert TikTok"
    WScript.Quit 1
End If

If WScript.Arguments.Count > 0 Then
    mode = LCase(WScript.Arguments(0))
Else
    mode = "tout"
End If

If mode = "bureau" Or mode = "tout" Then
    lienBureau = shell.SpecialFolders("Desktop") & "\LiveAlert TikTok.lnk"
    CreerRaccourci lienBureau
    If mode = "bureau" Then
        MsgBox "Raccourci cree sur le Bureau :" & vbCrLf & _
               """LiveAlert TikTok""", vbInformation, "LiveAlert TikTok"
    End If
End If

If mode = "demarrage" Or mode = "tout" Then
    lienDemarrage = shell.SpecialFolders("Startup") & "\LiveAlert TikTok.lnk"
    CreerRaccourci lienDemarrage
    If mode = "demarrage" Then
        MsgBox "LiveAlert demarrera automatiquement avec Windows." & vbCrLf & vbCrLf & _
               "Pour annuler : supprime le raccourci" & vbCrLf & _
               "« LiveAlert TikTok » du dossier Demarrage.", _
               vbInformation, "LiveAlert TikTok"
    End If
End If

If mode = "tout" Then
    MsgBox "Raccourcis crees :" & vbCrLf & _
           "- Bureau" & vbCrLf & _
           "- Demarrage automatique", vbInformation, "LiveAlert TikTok"
End If

WScript.Quit 0


Sub CreerRaccourci(chemin)
    Dim lien
    Set lien = shell.CreateShortcut(chemin)
    lien.TargetPath = pythonw
    lien.Arguments = """" & script & """"
    lien.WorkingDirectory = dossier
    If fso.FileExists(icone) Then
        lien.IconLocation = icone
    End If
    lien.Description = "Alerte quand un createur TikTok passe en LIVE"
    lien.Save
End Sub
