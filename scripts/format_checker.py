
import pandas as pd
import sys
import pathlib

NB_rows = 41663
NB_cols = 9
ERR = 0

def testLabels(pred, LABS=[0,1]):
    err = 0
    for p in pred:
        if not p in LABS:
          print("error tag:", p)
          err += 1
    if err == 0:
        print("check labels --> OK")
    return err

def checkResultFile(fname):
    global ERR
    ext = pathlib.Path(fname).suffix
    if ext != '.csv':
       print('Your csv file shoud have ".csv" extension')
       ERR += 1
    else:
       print('check extension --> OK')

    try:
       df = pd.read_csv('file.csv',encoding='ISO-8859-1')
       print('Your csv file has header!!! Suppress it!')
       ERR += 1
    except:
       df = pd.read_csv(fname, header=None)
       print('check no header --> OK')
    (r,c) = df.shape

    ERR = 0
    if r != NB_rows:
       print('Your file contains',r,'rows.', NB_rows, 'are expected!!!')
       ERR += 1
    else:
       print('check #rows --> OK')
    if c != NB_cols:
       print('Your file contains',c,'cols.', NB_cols, 'are expected!!!')
       ERR += 1
    else:
       print('check #cols --> OK')
    if ERR == 0:
      y_pred = df.iloc[:,7]
      ERR += testLabels(y_pred)
    else:
      ERR += 1

    return ERR

if __name__ == '__main__':
    if len(sys.argv)<2:
        print("usage: checkResultFile <fileName>")
    else:
        err = checkResultFile(sys.argv[1])

    if err == 0:
        print("So far so good!!!")
    else:
        print("Please correct the error(s) before submitting")
