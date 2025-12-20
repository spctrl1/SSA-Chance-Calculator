#Requires AutoHotkey v2.0
#SingleInstance Force

MyGui := Gui(, "SSA Probability Calc")
MyGui.SetFont("s10", "Segoe UI")

MyGui.Add("Text", "xm Section", "Double Passive (500B Cost)")
MyGui.SetFont("s8 cGray")
MyGui.Add("Text", "yp+20", "Input in Quadrillions (e.g. 400T = 0.4, 1.55qd = 1.55)")
MyGui.SetFont("s10 cBlack")
InputHoney := MyGui.Add("Edit", "w250 vUserHoney")
Radio5 := MyGui.Add("Radio", "vTargetChoice Checked", "5/5 Stats (1 in 1,890)")
Radio4 := MyGui.Add("Radio",, "4/5 Stats (1 in 378)")
MyGui.Add("Button", "w100 x+20 yp-5", "Calculate").OnEvent("Click", CalculateChanceDouble)
ResultText := MyGui.Add("Text", "xm w400 h60 cBlue", "")
MyGui.Add("Text", "xm w420 h2 0x10") ; ze line
MyGui.Add("Text", "xm Section", "Single Passive (10B Cost)")
MyGui.SetFont("s8 cGray")
MyGui.Add("Text", "yp+20", "Input in Trillions (e.g. 700B = 0.7, 3.5t = 3.5)")
MyGui.SetFont("s10 cBlack")

; singles
InputHoneySingle := MyGui.Add("Edit", "w250 vUserHoneySingle")

RadioSingle5 := MyGui.Add("Radio", "vTargetChoiceSingle Group Checked", "5/5 Stats (1 in 756)")
RadioSingle4 := MyGui.Add("Radio",, "4/5 Stats (1 in 151)")
MyGui.Add("Button", "w100 x+20 yp-5", "Calculate").OnEvent("Click", CalculateChanceSingle)
ResultTextSingle := MyGui.Add("Text", "xm w400 h60 cGreen", "")

; me 
MyGui.Add("Text", "xm w420 h2 0x10") ; Divider Line
MyGui.SetFont("s8 cGray")
MyGui.Add("Text", "xm y+5 w420 Center", "CHATGPT WHATS MY NAME!!1. Made by 45LEGEND_X (discord - spctrl)") 
MyGui.SetFont("s10 cBlack")

MyGui.Show()

CalculateChanceDouble(*)
{
    savedInfo := MyGui.Submit(0)
    honeyQ := savedInfo.UserHoney

    if !IsNumber(honeyQ) {
        ResultText.Value := "Please enter a valid number."
        return
    }

    attempts := Floor(honeyQ * 2000)

    if (attempts <= 0) {
        ResultText.Value := "Need at least 0.0005 QD."
        return
    }

    if (savedInfo.TargetChoice == 1) {
        odds := 1 / 1890
        stratName := "5/5 Perfect DP"
    } else {
        odds := 1 / 378
        stratName := "4/5 Specific DP"
    }

    probFail := (1 - odds)**attempts
    probSuccess := (1 - probFail) * 100

    ResultText.Value := "Target: " . stratName . "`n"
                      . "Rolls: " . attempts . "`n"
                      . "Chance: " . Format("{:.4f}", probSuccess) . "%"
}

CalculateChanceSingle(*)
{
    savedInfo := MyGui.Submit(0)
    honeyT := savedInfo.UserHoneySingle

    if !IsNumber(honeyT) {
        ResultTextSingle.Value := "Please enter a valid number."
        return
    }

    attempts := Floor(honeyT * 100)

    if (attempts <= 0) {
        ResultTextSingle.Value := "Need at least 0.01 T (10B)."
        return
    }

    if (savedInfo.TargetChoiceSingle == 1) {
        odds := 1 / 756
        stratName := "5/5 Perfect Solo"
    } else {
        odds := 5 / 756
        stratName := "4/5 Specific Solo"
    }

    probFail := (1 - odds)**attempts
    probSuccess := (1 - probFail) * 100

    ResultTextSingle.Value := "Target: " . stratName . "`n"
                            . "Rolls: " . attempts . "`n"
                            . "Chance: " . Format("{:.4f}", probSuccess) . "%"
}