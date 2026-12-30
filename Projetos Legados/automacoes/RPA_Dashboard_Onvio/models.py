
colums = {
    ('employees-registrations', 'taxpayers-registrations', 'interns-registrations') : ["admissionDate",
                                                                                       "lastUpdated",
                                                                                       "clientExpanded",
                                                                                       "genericStatus",
                                                                                       "staffResponsibleExpanded"
                                                                                       ],

    ('payroll-entries') :  ["effectiveDate",
                                                "genericLastUpdated",
                                                "clientExpanded",
                                                "genericStatus",
                                                "staffResponsibleExpanded"
                                                ],

    
    (f'{None}') : ["departmentId","created","lastUpdated","clientExpanded","genericStatus","staffResponsibleExpanded"],

    ('employee-leave', 'termination-calculations', 'prior-notice-terminations', 'vacation-calculations','prior-notice-vacations') :
                                                                                                                                     ["created",
                                                                                                                                      "lastUpdated",
                                                                                                                                      "clientExpanded",
                                                                                                                                      "genericStatus",
                                                                                                                                      "staffResponsibleExpanded"
                                                                                                                                      ]
}

