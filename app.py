import pandas as pd
import numpy as np
import streamlit as st
st.title("CDR Analyzer")

df=pd.read_csv('calls.csv')# here you can use delimmiter='\t', if it is someother type if file
#print(df.head())
#--------------------------------
# to describe
# print(df.describe())
#--------------------
# print(df['duration_sec'].value_counts()) # this take any unique value in the column and tell how many rows are there for that
#-------------------------------
#cleaning the data
#df.dropna() # this generate a new data frame , to do it to the original dtataframe , use df.dropna(inplace=True)

#adding the column

# df['2xRoom] = df['room number']*2
#--------------------------------
# whole data you can use
# df
#-----------------
#df['duration_sec'].isna() # produce a seperate data frame with true and false value, if na, then true other wise false
st.subheader("Entire data loaded")
st.write(df)
# to get the top 3 calle
df1=df['caller'].value_counts()
st.subheader("Top 3 most calling person")
st.write(df1.head(3))
df['timestamp']=pd.to_datetime(df['timestamp'])


#creating a dataframe
df2=pd.DataFrame({'caller':df['caller'],'hour':df['timestamp'].dt.hour})
early_calls=df2[df2['hour']<5]
df3=early_calls.value_counts('caller')[early_calls.value_counts('caller')>1]
st.subheader("Suspicious caller list")
st.write(df3)

