#ifndef DUMMYTABLEMODEL_H
#define DUMMYTABLEMODEL_H

#include <QAbstractTableModel>
#include <QDateTime>
#include <QVector>

// 继承 QAbstractTableModel，随便生成几行虚拟数据给 QTableView 用
class DummyTableModel : public QAbstractTableModel
{
    Q_OBJECT
public:
    enum Column {
        ColId = 0,
        ColName,
        ColStatus,
        ColValue,
        ColTime,
        ColumnCount
    };

    explicit DummyTableModel(int rows = 20, QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = QModelIndex()) const override;
    int columnCount(const QModelIndex &parent = QModelIndex()) const override;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const override;
    bool setData(const QModelIndex &index, const QVariant &value, int role = Qt::EditRole) override;
    Qt::ItemFlags flags(const QModelIndex &index) const override;
    QVariant headerData(int section, Qt::Orientation orientation, int role = Qt::DisplayRole) const override;

    // 重新生成 rows 行虚拟数据
    void regenerate(int rows);

private:
    struct Row {
        int id;
        QString name;
        QString status;
        double value;
        QDateTime time;
    };

    void fillDummy(int n);

    QVector<Row> m_rows;
};

#endif // DUMMYTABLEMODEL_H
