from pandas import DataFrame

class Judge():
    '''
        Audita um df verificando sua estrutura e integridade.

        Verificar se cada planilha possui todas as colunas obrigatórias para o seu
        respectivo tipo.

        Parameters
        ----------
        df : DataFrame
            df que sera auditado
        sufix: str
            "titulo" do df que sera comparação no dict
        dict_audit: dict[tuple[str], list[str]]
            dicionario que define quais colunas cada tipo de planilha deve ter.

        Attributes
        ----------
        df : DataFrame
            df que sera auditado
        sufix: str
            "titulo" do df que sera comparação no dict
        dict_audit: dict[tuple[str], list[str]]
            dicionario que define quais colunas cada tipo de planilha deve ter.
    '''
    def __init__(self, df:DataFrame, sufix:str, dict_audit:dict[tuple[str,...], list[str]]) -> None:
        '''
        Initialize Judge class
        '''
        self.df = df
        self.sufix = sufix
        self.dict_audit = dict_audit

    def _catch_df_columns(self) -> list[str]:
        '''
        returns list of string of the self.df
        '''
        return self.df.columns.to_list()

    def _catch_list_of_columns(self,sufix, dict_audit) -> list[str]:
        '''
        get the list of columns what need to be in the self.df
        '''
        print(sufix)
        if sufix == None:
            return dict_audit[(f'{None}')]
        for k,i in dict_audit.items():
            if sufix in k:
                return i

    def _haveToStay(self, df_column, fix_columns) -> bool:
        '''
        verify if a column has to stay or drop the df
        '''
        if df_column in fix_columns:
            return True
        return False

    def _drop_desnecessry_columns(self, c) ->None:
        '''
        remove c (colum) from the self.df
        '''
        self.df.drop(columns= c, inplace=True, errors='ignore')
        
    def _complete_columns(self, df_columns,fix_columns) -> None:
        '''
        Append the fix columns that is not in df_columns yet 
        '''
        for cfix in fix_columns:
            if cfix not in df_columns:
                self.df[cfix] = None

    def judge(self)-> None:
        '''
        Callable funciton.
        
        Orchestrate all the judge process
        '''

        df_columns = self._catch_df_columns()
        fix_columns = self._catch_list_of_columns(self.sufix,self.dict_audit)
        for c in df_columns:
            if not self._haveToStay(c,fix_columns):
                self._drop_desnecessry_columns(c)
        self._complete_columns(df_columns, fix_columns)
        
        
            
